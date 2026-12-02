import pytest
from fastapi.testclient import TestClient

from causaltwin.api import store
from causaltwin.api.main import app

client = TestClient(app)

SMALL = {"seed": 42, "n_steps": 1440, "n_events": 6, "window": None}


@pytest.fixture(scope="module")
def discovery():
    store.discoveries.clear()
    store.models.clear()
    resp = client.post("/api/discovery", json=SMALL)
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.fixture(scope="module")
def model(discovery):
    resp = client.post("/api/model", json={"discovery_id": discovery["id"], "regressor": "linear"})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_scenarios():
    body = client.get("/api/scenarios").json()
    names = {s["name"] for s in body}
    assert {"baseline", "bad_deploy", "config_push", "traffic_spike", "compound"} <= names
    bad = next(s for s in body if s["name"] == "bad_deploy")
    assert bad["incident_window"] == [600, 780] and bad["events"][0]["kind"] == "deploy"


def test_truth_graph():
    body = client.get("/api/graph/truth").json()
    assert len(body["edges"]) == 18 and body["outcome"] == "outage"
    assert body["confounders"] == ["traffic_rps"]
    assert {"source": "memory_util", "target": "gc_pause_ms", "lag": 1} in body["edges"]


def test_discovery_run_get_and_cache(discovery):
    assert discovery["id"].startswith("disc_")
    assert discovery["graph"]["method"] == "pcmciplus"
    assert 0 <= discovery["evaluation"]["f1"] <= 1
    again = client.post("/api/discovery", json=SMALL).json()
    assert again["id"] == discovery["id"]  # same request -> same id
    got = client.get(f"/api/discovery/{discovery['id']}").json()
    assert got["graph"]["links"] == discovery["graph"]["links"]


def test_stability_sorted(discovery):
    links = client.get(f"/api/discovery/{discovery['id']}/stability").json()["links"]
    supports = [lk["support"] for lk in links]
    assert supports == sorted(supports, reverse=True)
    assert all(lk["source"] != lk["target"] for lk in links)


def test_unknown_ids_are_404():
    assert client.get("/api/discovery/disc_nope").status_code == 404
    assert client.get("/api/discovery/disc_nope/stability").status_code == 404
    assert client.get("/api/model/model_nope").status_code == 404
    assert client.post("/api/model", json={"discovery_id": "x"}).status_code == 404
    assert client.post("/api/graph/fuse", json={"ids": ["x"]}).status_code == 404


def test_request_validation_is_422():
    assert client.post("/api/discovery", json={"method": "magic"}).status_code == 422
    assert client.post("/api/discovery", json={"n_steps": 10}).status_code == 422


def test_fuse(discovery):
    other = client.post("/api/discovery", json=SMALL | {"seed": 7}).json()
    resp = client.post(
        "/api/graph/fuse", json={"ids": [discovery["id"], other["id"]], "min_support": 0.5}
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["graph"]["method"] == "fused" and body["sources"] == [discovery["id"], other["id"]]
    assert all(lk["support"] in (0.5, 1.0) for lk in body["stability"])
    assert client.get(f"/api/discovery/{body['id']}").status_code == 200


def test_model_fit_and_get(model, discovery):
    assert model["id"].startswith("model_") and model["discovery_id"] == discovery["id"]
    summary = model["summary"]
    assert summary["regressor"] == "linear" and summary["outcome"] == "outage"
    names = {n["name"] for n in summary["nodes"]}
    assert "deploy" not in names
    assert client.get(f"/api/model/{model['id']}").json()["summary"] == summary


def test_whatif_with_truth(model):
    req = {
        "model_id": model["id"],
        "scenario": "traffic_spike",
        "interventions": [{"variable": "traffic_spike", "value": 0}],
        "n_runs": 4,
        "compare_truth": True,
        "trajectories": ["api_latency_ms"],
    }
    resp = client.post("/api/whatif", json=req)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["window"] == [330, 390] and body["rollout"] == [270, 390]
    assert body["truth"]["observed"] > 0.5 and body["truth"]["intervened"] == 0.0
    assert 0 <= body["learned"]["intervened"] <= 1
    traj = body["trajectories"]["api_latency_ms"]
    assert set(traj) == {
        "learned_observed",
        "learned_intervened",
        "truth_observed",
        "truth_intervened",
    }
    assert all(len(v) == 60 for v in traj.values())
    again = client.post("/api/whatif", json=req).json()
    assert again == body  # deterministic


def test_whatif_validation(model):
    base = {"model_id": model["id"], "scenario": "bad_deploy"}
    bad_var = base | {"interventions": [{"variable": "nope", "value": 1}]}
    assert client.post("/api/whatif", json=bad_var).status_code == 422
    bad_sc = base | {"scenario": "nope", "interventions": [{"variable": "deploy", "value": 0}]}
    assert client.post("/api/whatif", json=bad_sc).status_code == 422
    bad_win = base | {"interventions": [{"variable": "deploy", "value": 0, "start": 5, "end": 1}]}
    assert client.post("/api/whatif", json=bad_win).status_code == 422
    out_of_range = base | {
        "interventions": [{"variable": "deploy", "value": 0}],
        "window": [0, 99999],
    }
    assert client.post("/api/whatif", json=out_of_range).status_code == 422
    missing_model = {
        "model_id": "model_x",
        "scenario": "bad_deploy",
        "interventions": [{"variable": "deploy", "value": 0}],
    }
    assert client.post("/api/whatif", json=missing_model).status_code == 404


def test_recommend_with_naive_and_judge(model):
    req = {
        "model_id": model["id"],
        "scenario": "config_push",
        "incident_seed": 42,
        "n_runs": 4,
        "judge": True,
        "judge_runs": 4,
    }
    resp = client.post("/api/recommend", json=req)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["incident"] == "config_push-42"
    causal = body["causal"]
    assert causal["method"] == "causal" and causal["recommendation"] is not None
    assert {"risk_before", "risk_after", "meets_target", "alternatives"} <= set(causal)
    assert body["naive"]["details"]["shap_ranking"]
    assert {v["method"] for v in body["verdicts"]} == {"causal", "naive"}
    assert all(
        v["verdict"] in {"prevented", "mitigated", "ineffective", "trap", "no_incident"}
        for v in body["verdicts"]
    )
    assert client.post("/api/recommend", json=req).json() == body  # deterministic


def test_recommend_validation(model):
    base = {"model_id": model["id"], "compare_naive": False}
    assert client.post("/api/recommend", json=base | {"scenario": "nope"}).status_code == 422
    assert client.post("/api/recommend", json=base | {"scenario": "baseline"}).status_code == 422
    missing = {"model_id": "model_x", "scenario": "config_push"}
    assert client.post("/api/recommend", json=missing).status_code == 404


def test_recommend_returns_no_ground_truth_unless_asked(model):
    req = {"model_id": model["id"], "scenario": "config_push", "n_runs": 3, "detection_delay": 7}
    body = client.post("/api/recommend", json=req).json()
    assert body["verdicts"] is None
    assert body["decision_time"] == 1100 + 7
    assert body["causal"]["window"] == [1107, 1180]
    assert body["causal"]["details"]["decision_time"] == 1107
    too_late = req | {"detection_delay": 200}
    assert client.post("/api/recommend", json=too_late).status_code == 422


def test_bootstrap_and_refute_routes(discovery):
    boot = client.post(f"/api/discovery/{discovery['id']}/bootstrap", json={"n_boot": 3})
    assert boot.status_code == 200, boot.text
    body = boot.json()
    assert body["report"]["n_boot"] == 3 and set(body["calibration"]) == {"high", "medium", "low"}
    assert all(0 <= e["stability"] <= 1 for e in body["report"]["edges"])
    again = client.post(f"/api/discovery/{discovery['id']}/bootstrap", json={"n_boot": 3})
    assert again.json() == body

    one = client.post(
        f"/api/discovery/{discovery['id']}/refute",
        json={
            "edges": [{"source": "traffic_rps", "target": "cpu_util", "lag": 0}],
            "num_simulations": 5,
        },
    )
    assert one.status_code == 200, one.text
    edge = one.json()["edges"][0]
    assert (
        edge["verdict"] in {"robust", "fragile", "inconclusive"} and edge["tests"] or edge["reason"]
    )
    bad = client.post(
        f"/api/discovery/{discovery['id']}/refute",
        json={"edges": [{"source": "nope", "target": "cpu_util"}]},
    )
    assert bad.status_code == 422
    assert client.post("/api/discovery/disc_x/bootstrap", json={}).status_code == 404


def test_whatif_with_uncertainty_interval(model):
    req = {
        "model_id": model["id"],
        "scenario": "traffic_spike",
        "interventions": [{"variable": "traffic_spike", "value": 0}],
        "n_runs": 4,
        "uncertainty": True,
        "ensemble_size": 2,
        "trajectories": [],
    }
    body = client.post("/api/whatif", json=req).json()
    iv = body["interval"]
    lo, hi = iv["effect_interval"]
    assert lo <= iv["effect"] <= hi and iv["level"] == 0.95
    assert len(iv["member_effects"]) == 2
    assert client.post("/api/whatif", json=req | {"level": 0.5}).status_code == 422


def test_drift_route_shift_and_control(model):
    shifted = client.post(
        "/api/drift", json={"model_id": model["id"], "n_steps": 4320, "n_events": 10, "seed": 7}
    )
    assert shifted.status_code == 200, shifted.text
    rep = shifted.json()["report"]
    assert shifted.json()["switch_at"] == 2160
    assert rep["status"] in {"drift_detected", "relearned"}
    assert rep["scan"]["drift"] is True
    control = client.post(
        "/api/drift",
        json={"model_id": model["id"], "n_steps": 4320, "n_events": 10, "seed": 7, "shift": None},
    )
    assert control.status_code == 200
    assert (
        client.post("/api/drift", json={"model_id": model["id"], "shift": "nope"}).status_code
        == 422
    )
