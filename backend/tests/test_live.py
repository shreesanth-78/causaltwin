import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from causaltwin.api.live import PREROLL
from causaltwin.api.main import app
from causaltwin.simulator import REGIME_SHIFTS, Event, Intervention
from causaltwin.simulator.stream import StreamingSimulator, outage_probability_forks

client = TestClient(app)


# --- streaming simulator -------------------------------------------------------------------


def test_streaming_simulator_is_deterministic_and_forkable():
    a, b = StreamingSimulator(5), StreamingSimulator(5)
    assert a.run(50) == b.run(50)
    assert a.t == 50
    f1, f2 = a.fork(9), a.fork(9)
    assert f1.run(20) == f2.run(20)
    assert a.t == 50  # forks never advance the original
    with pytest.raises(ValueError):
        a.run(-1)


def test_events_regimes_and_interventions_take_effect():
    sim = StreamingSimulator(1)
    sim.run(30)
    sim.add_event(Event("config_push", 30, 90, 1.0))
    rows = sim.run(60)
    assert all(r["config_push"] == 1.0 for r in rows)
    assert sum(r["outage"] for r in rows) > 30
    with pytest.raises(ValueError):
        sim.add_event(Event("deploy", 10, 20, 1.0))

    base, shifted = StreamingSimulator(2), StreamingSimulator(2)
    shifted.set_regime("cache_bypass_cpu_db", REGIME_SHIFTS["cache_bypass_cpu_db"], at=0)
    db_base = np.mean([r["db_connections"] for r in base.run(300)])
    db_shift = np.mean([r["db_connections"] for r in shifted.run(300)])
    assert db_shift > db_base + 5 and shifted.regime == "cache_bypass_cpu_db"
    with pytest.raises(ValueError):
        shifted.set_regime(None, REGIME_SHIFTS["cache_bypass_cpu_db"], at=10)

    sim2 = StreamingSimulator(3)
    sim2.add_interventions([Intervention("cpu_util", 55.0, 0, 10)])
    assert all(r["cpu_util"] == 55.0 for r in sim2.run(10))


def test_fork_probability_uses_common_seeds():
    sim = StreamingSimulator(4)
    sim.run(10)
    sim.add_event(Event("config_push", 10, 70, 1.0))
    p_obs, runs = outage_probability_forks(sim, 60, [], range(3))
    p_fix, _ = outage_probability_forks(
        sim, 60, [Intervention("config_push", 0.0, 10, 70)], range(3)
    )
    assert p_obs > 0.5 and p_fix < 0.05 and len(runs) == 3
    with pytest.raises(ValueError):
        outage_probability_forks(sim, 5, [], [])


# --- live API ------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def session():
    resp = client.post("/api/live/session", json={"seed": 42, "fast": True})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_catalogs():
    levers = client.get("/api/levers").json()
    assert {lv["variable"] for lv in levers} >= {"deploy", "cpu_util", "db_connections"}
    regimes = client.get("/api/regimes").json()
    shift = next(r for r in regimes if r["name"] == "cache_bypass_cpu_db")
    assert shift["adds"] == [["cpu_util", "db_connections", 0]]
    assert shift["removes"] == [["config_push", "cache_hit_rate", 0]]


def test_session_starts_with_preroll_and_graph(session):
    assert session["time"] == PREROLL and len(session["rows"]) == 720
    assert session["regime"] is None and session["graph_version"] == 1
    roles = {n["id"]: n["role"] for n in session["graph"]["nodes"]}
    assert roles["deploy"] == "event" and roles["outage"] == "outcome"
    assert all(e["status"] == "kept" for e in session["graph"]["edges"])
    assert all(0 <= e["support"] <= 1 for e in session["graph"]["edges"])


def test_step_inject_and_state(session):
    sid = session["id"]
    t0 = client.get(f"/api/live/{sid}", params={"tail": 0}).json()["time"]
    inj = client.post(
        f"/api/live/{sid}/inject", json={"kind": "config_push", "magnitude": 1.0, "duration": 30}
    ).json()
    assert inj["event"]["start"] == t0 and inj["event"]["end"] == t0 + 30
    assert inj["active_events"][0]["kind"] == "config_push"
    stepped = client.post(f"/api/live/{sid}/step", json={"n": 20}).json()
    assert stepped["time"] == t0 + 20 and len(stepped["rows"]) == 20
    assert stepped["rows"][0]["minute"] == t0
    assert all(r["config_push"] == 1.0 for r in stepped["rows"])
    state = client.get(f"/api/live/{sid}", params={"tail": 5}).json()
    assert len(state["rows"]) == 5 and state["rows"][-1]["minute"] == t0 + 19
    assert client.post(f"/api/live/{sid}/step", json={"n": 0}).status_code == 422


def test_stream_emits_ticks_then_end(session):
    sid = session["id"]
    t0 = client.get(f"/api/live/{sid}", params={"tail": 0}).json()["time"]
    with client.stream(
        "GET", f"/api/live/{sid}/stream", params={"interval_ms": 0, "steps": 3, "max_ticks": 4}
    ) as resp:
        assert resp.headers["content-type"].startswith("text/event-stream")
        text = "".join(resp.iter_text())
    blocks = [b for b in text.split("\n\n") if b.strip()]
    kinds = [b.split("\n")[0] for b in blocks]
    assert kinds == ["event: tick"] * 4 + ["event: end"]
    ticks = [json.loads(b.split("data: ", 1)[1]) for b in blocks[:4]]
    assert [t["time"] for t in ticks] == [t0 + 3, t0 + 6, t0 + 9, t0 + 12]
    assert all(len(t["rows"]) == 3 for t in ticks)


def test_whatif_with_interval_and_truth(session):
    sid = session["id"]
    client.post(f"/api/live/{sid}/inject", json={"kind": "config_push", "duration": 60})
    body = client.post(
        f"/api/live/{sid}/whatif",
        json={
            "interventions": [{"variable": "config_push", "value": 0}],
            "horizon": 30,
            "n_runs": 5,
            "uncertainty": True,
            "ensemble_size": 2,
            "compare_truth": True,
            "truth_runs": 3,
        },
    ).json()
    t = body["time"]
    assert body["window"] == [t, t + 30]
    assert body["truth"]["observed"] > body["truth"]["intervened"]
    lo, hi = body["interval"]["effect_interval"]
    assert lo <= body["learned"]["effect"] <= hi
    traj = body["trajectories"]["api_latency_ms"]
    assert set(traj) == {
        "learned_observed",
        "learned_intervened",
        "truth_observed",
        "truth_intervened",
    }
    assert all(len(v) == 30 for v in traj.values())
    bad = {"interventions": [{"variable": "nope", "value": 1}]}
    assert client.post(f"/api/live/{sid}/whatif", json=bad).status_code == 422


def test_recommend_with_naive_and_judge(session):
    sid = session["id"]
    client.post(f"/api/live/{sid}/inject", json={"kind": "config_push", "duration": 90})
    client.post(f"/api/live/{sid}/step", json={"n": 5})
    body = client.post(
        f"/api/live/{sid}/recommend",
        json={"horizon": 40, "n_runs": 5, "judge": True, "judge_runs": 3},
    ).json()
    assert body["causal"]["method"] == "causal" and body["causal"]["recommendation"]
    assert body["causal"]["details"]["decision_time"] == body["time"]
    assert body["naive"]["details"]["shap_ranking"]
    assert {v["method"] for v in body["verdicts"]} == {"causal", "naive"}
    assert all(v["true_risk_before"] > 0.05 for v in body["verdicts"])


def test_regime_shift_and_forced_relearn(session):
    sid = session["id"]
    assert client.post(f"/api/live/{sid}/regime", json={"shift": "nope"}).status_code == 422
    shifted = client.post(f"/api/live/{sid}/regime", json={"shift": "cache_bypass_cpu_db"}).json()
    assert shifted["regimes"][-1]["name"] == "cache_bypass_cpu_db"
    client.post(f"/api/live/{sid}/step", json={"n": 30})
    assert (
        client.get(f"/api/live/{sid}", params={"tail": 0}).json()["regime"] == "cache_bypass_cpu_db"
    )
    body = client.post(f"/api/live/{sid}/relearn", json={"force": True, "window": 720}).json()
    assert body["status"] in {"relearned", "relearned_forced"}
    assert body["graph_version"] == 2
    statuses = {e["status"] for e in body["graph"]["edges"]}
    assert statuses <= {"kept", "added", "removed", "retained"}
    assert body["drift"]["status"] == body["status"]


def test_relearn_needs_enough_data_and_unknown_session_404():
    fresh = client.post("/api/live/session", json={"seed": 42, "fast": True}).json()
    body = client.post(f"/api/live/{fresh['id']}/relearn", json={}).json()
    assert body["status"] == "insufficient_data" and body["graph_version"] == 1
    for method, path in (
        ("get", "/api/live/nope"),
        ("post", "/api/live/nope/step"),
        ("post", "/api/live/nope/relearn"),
        ("get", "/api/live/nope/stream"),
    ):
        resp = getattr(client, method)(path, **({"json": {}} if method == "post" else {}))
        assert resp.status_code == 404


def test_drift_detected_on_live_session_after_regime_shift():
    s = client.post("/api/live/session", json={"seed": 42, "fast": True}).json()
    sid = s["id"]
    client.post(f"/api/live/{sid}/step", json={"n": 720})
    client.post(f"/api/live/{sid}/regime", json={"shift": "cache_bypass_cpu_db"})
    shift_at = client.get(f"/api/live/{sid}", params={"tail": 0}).json()["time"]
    client.post(f"/api/live/{sid}/step", json={"n": 1440})
    body = client.post(f"/api/live/{sid}/relearn", json={}).json()
    assert body["status"] in {"drift_detected", "relearned"}
    assert abs(body["change_point"] - shift_at) <= 360
    assert "db_connections" in body["changed_nodes"]


def test_retain_unobserved_keeps_edges_without_new_evidence():
    from causaltwin.api.live import retain_unobserved
    from causaltwin.discovery import DiscoveredGraph, Link

    names = ("deploy", "cpu_util", "db_connections", "outage")
    old = DiscoveredGraph(
        names,
        [
            Link("deploy", "cpu_util", 0),
            Link("cpu_util", "outage", 0),
            Link("cpu_util", "db_connections", 0),
        ],
        "old",
    )
    new = DiscoveredGraph(
        names, [Link("db_connections", "cpu_util", 0)], "new", dropped=("deploy",)
    )
    merged, retained = retain_unobserved(old, new)
    assert retained == {("deploy", "cpu_util")}  # only edges touching the unobserved variable
    assert merged.directed_summary() == {("db_connections", "cpu_util"), ("deploy", "cpu_util")}
    assert retain_unobserved(old, DiscoveredGraph(names, [], "n"))[1] == set()


def test_background_incidents_are_seeded_and_deterministic():
    def run() -> list[dict]:
        s = client.post(
            "/api/live/session", json={"seed": 42, "fast": True, "background_rate": 24}
        ).json()
        client.post(f"/api/live/{s['id']}/step", json={"n": 1440})
        return client.get(f"/api/live/{s['id']}", params={"tail": 0}).json()["events"]

    a, b = run(), run()
    assert a == b and len(a) >= 3
    assert all(e["label"] == "background" and e["start"] >= PREROLL for e in a)
    quiet = client.post("/api/live/session", json={"seed": 42, "fast": True}).json()
    client.post(f"/api/live/{quiet['id']}/step", json={"n": 480})
    assert client.get(f"/api/live/{quiet['id']}", params={"tail": 0}).json()["events"] == []


def test_quiet_relearn_retains_event_edges():
    s = client.post("/api/live/session", json={"seed": 42, "fast": True}).json()
    sid = s["id"]
    client.post(f"/api/live/{sid}/step", json={"n": 720})
    body = client.post(f"/api/live/{sid}/relearn", json={"force": True, "window": 1440}).json()
    assert body["status"] == "relearned_forced"
    # No incident ever fired in this quiet stream: event edges are retained, not removed.
    assert {"deploy", "config_push", "traffic_spike"} <= set(body["unobserved"])
    assert all(e[0] not in body["unobserved"] for e in body["edges_removed"])
    statuses = {e["status"] for e in body["graph"]["edges"]}
    assert "retained" in statuses
