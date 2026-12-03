"""Model cache, warm-up, error handling and input validation (API hardening)."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from causaltwin.api import learned
from causaltwin.api.main import app
from causaltwin.config import get_settings

client = TestClient(app)


# --- learned-model cache -------------------------------------------------------------------


@pytest.fixture
def stub_build(monkeypatch, tmp_path):
    """Replace learning with a cheap stub and use an empty cache directory."""
    calls: list[tuple[int, bool]] = []

    def build(seed, fast):
        calls.append((seed, fast))
        return learned.Learned(
            graph=f"g{seed}", model=f"m{fast}", train_frame=None, discovery_frame=None
        )

    monkeypatch.setattr(learned, "build", build)
    monkeypatch.setattr(get_settings(), "cache_dir", str(tmp_path))
    monkeypatch.setattr(get_settings(), "cache_enabled", True)
    saved = dict(learned._memory), dict(learned._status)
    learned.clear_memory()
    yield calls
    learned.clear_memory()
    learned._memory.update(saved[0])
    learned._status.update(saved[1])


def test_learned_side_is_saved_and_reloaded_from_disk(stub_build, tmp_path):
    first = learned.learned_for(901, True)
    assert stub_build == [(901, True)] and first.graph == "g901"
    path = learned.cache_path(901, True)
    assert path.parent == tmp_path and path.is_file()
    assert learned.code_fingerprint() in path.name and "fast" in path.name

    assert learned.learned_for(901, True) is first  # memory hit, no new build
    learned.clear_memory()
    again = learned.learned_for(901, True)
    assert stub_build == [(901, True)] and again.graph == "g901"
    assert learned.status(901)["fast"]["source"] == "disk"


def test_corrupt_cache_file_is_discarded_and_relearned(stub_build):
    path = learned.cache_path(902, False)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not a pickle")
    out = learned.learned_for(902, False)
    assert out.graph == "g902" and stub_build == [(902, False)]
    assert learned.status(902)["full"]["source"] == "learned"
    assert path.read_bytes() != b"not a pickle"


def test_cache_can_be_disabled(stub_build, monkeypatch):
    monkeypatch.setattr(get_settings(), "cache_enabled", False)
    assert learned.cache_path(903, True) is None
    learned.learned_for(903, True)
    learned.clear_memory()
    learned.learned_for(903, True)
    assert stub_build == [(903, True), (903, True)]


def test_fast_session_does_not_wait_behind_a_full_one(stub_build, monkeypatch):
    release = threading.Event()
    stub = learned.build

    def slow_full(seed, fast):
        if not fast:
            release.wait(5)
        return stub(seed, fast)

    monkeypatch.setattr(learned, "build", slow_full)
    full = threading.Thread(target=learned.learned_for, args=(904, False))
    full.start()
    time.sleep(0.1)
    assert learned.status(904)["full"]["state"] == "learning"
    t0 = time.perf_counter()
    learned.learned_for(904, True)
    assert time.perf_counter() - t0 < 1.0
    release.set()
    full.join(5)
    assert learned.status(904)["full"]["state"] == "ready"


def test_warm_up_runs_in_the_background_and_reports_status(stub_build):
    assert learned.warm_up("none") is None
    thread = learned.warm_up("both", seed=905)
    thread.join(5)
    st = learned.status(905)
    assert st["full"]["state"] == "ready" and st["fast"]["state"] == "ready"
    assert sorted(stub_build) == [(905, False), (905, True)]


def test_failed_learning_is_reported_not_cached(stub_build, monkeypatch):
    def broken(seed, fast):
        raise RuntimeError("boom")

    monkeypatch.setattr(learned, "build", broken)
    with pytest.raises(RuntimeError):
        learned.learned_for(906, True)
    st = learned.status(906)["fast"]
    assert st["state"] == "failed" and "boom" in st["error"]
    assert not learned.cache_path(906, True).exists()


# --- API errors and validation ---------------------------------------------------------


def test_health_reports_model_status():
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert set(body["models"]) == {"full", "fast"}
    assert body["models"]["full"]["state"] in {"idle", "learning", "ready", "failed"}


def test_unexpected_errors_return_json_with_an_error_id(monkeypatch):
    import causaltwin.api.live as live

    def broken(seed, fast):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(live, "learned_for", broken)
    res = TestClient(app, raise_server_exceptions=False).post(
        "/api/live/session", json={"fast": True}
    )
    assert res.status_code == 500
    body = res.json()
    assert body["type"] == "RuntimeError" and len(body["error_id"]) == 8
    assert body["error_id"] in body["detail"] and "disk on fire" not in body["detail"]


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/live/session", {"seed": -1, "fast": True}),
        ("/api/live/session", {"seed": 2**32, "fast": True}),
        ("/api/discovery", {"seed": -5}),
        ("/api/recommend", {"model_id": "x", "scenario": "config_push", "incident_seed": -1}),
    ],
)
def test_out_of_range_seeds_are_rejected(path, body):
    assert client.post(path, json=body).status_code == 422


@pytest.fixture(scope="module")
def sid():
    resp = client.post("/api/live/session", json={"seed": 42, "fast": True})
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


@pytest.mark.parametrize(
    ("interventions", "message"),
    [
        ([{"variable": "outage", "value": 0}], "cannot be set"),
        ([{"variable": "cpu_util", "value": 1e12}], "outside its range"),
        ([{"variable": "deploy", "value": 5}], "outside its range"),
        ([{"variable": "cache_hit_rate", "value": -0.1}], "outside its range"),
        (
            [{"variable": "cpu_util", "value": 40}, {"variable": "cpu_util", "value": 60}],
            "repeated",
        ),
        ([{"variable": "warp_drive", "value": 1}], "Unknown variable"),
    ],
)
def test_whatif_rejects_meaningless_interventions(sid, interventions, message):
    res = client.post(f"/api/live/{sid}/whatif", json={"interventions": interventions})
    assert res.status_code == 422 and message in res.json()["detail"]


def test_whatif_accepts_the_edges_of_a_domain(sid):
    ok = [{"variable": "cache_hit_rate", "value": 1.0}, {"variable": "deploy", "value": 0}]
    assert (
        client.post(f"/api/live/{sid}/whatif", json={"interventions": ok, "n_runs": 2}).status_code
        == 200
    )


def test_cors_allows_the_dev_dashboard_and_rejects_unknown_origins():
    ok = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"
    bad = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in bad.headers


def test_interval_ensemble_is_cached_on_disk_and_prebuilt(stub_build, monkeypatch):
    fits: list[tuple[int, int]] = []

    def fit(learned_side, k, seed):
        fits.append((seed, k))
        return {"members": k, "graph": learned_side.graph}

    monkeypatch.setattr(learned, "fit_ensemble", fit)
    first = learned.ensemble_for(907, True, 3)
    assert first == {"members": 3, "graph": "g907"} and fits == [(907, 3)]
    path = learned.ensemble_cache_path(907, True, 3)
    assert path.is_file() and path.name.endswith("-ens3.pkl")
    assert learned.ensemble_for(907, True, 3) is first
    learned.clear_memory()
    assert learned.ensemble_for(907, True, 3) == first and fits == [(907, 3)]

    status = learned.prebuild("fast", seed=908, ensemble_k=2)
    assert status["fast"]["state"] == "ready" and (908, 2) in fits
    assert learned.ensemble_cache_path(908, True, 2).is_file()


def test_module_prebuild_writes_a_cache_the_server_can_load(stub_build, monkeypatch):
    """The image build step (`python -m causaltwin.api.learned`) must not pickle __main__ types."""
    import runpy
    import sys

    monkeypatch.setattr(learned, "fit_ensemble", lambda side, k, seed: {"members": k})
    monkeypatch.setattr(get_settings(), "random_seed", 909)
    monkeypatch.setattr(sys, "argv", ["learned", "fast"])
    runpy.run_module("causaltwin.api.learned", run_name="__main__")
    assert stub_build == [(909, True)]
    learned.clear_memory()
    reloaded = learned._load(learned.cache_path(909, True))
    assert isinstance(reloaded, learned.Learned) and reloaded.graph == "g909"
