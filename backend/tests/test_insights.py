"""Inspector annotations, edge refutation, grounded narrative and scoreboard (live API)."""

import pytest
from fastapi.testclient import TestClient

from causaltwin.api import reports
from causaltwin.api.main import app
from causaltwin.explain.narrative import causal_paths, narrate

client = TestClient(app)


@pytest.fixture(scope="module")
def sid():
    resp = client.post("/api/live/session", json={"seed": 42, "fast": True})
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


def test_graph_view_annotates_edges_and_scores_the_graph(sid):
    graph = client.get(f"/api/live/{sid}?tail=0").json()["graph"]
    score = graph["score"]
    assert 0 < score["f1"] <= 1 and score["regime"] is None
    for e in graph["edges"]:
        assert e["confidence"] in {"high", "medium", "low"}
        # A fast session is not the graph the confidence report covers.
        assert e["confidence_basis"] == "window_support" and e["stability"] == e["support"]
        assert isinstance(e["in_truth"], bool)
    assert any(e["in_truth"] for e in graph["edges"])


def test_benchmark_edge_confidence_matches_report_seed():
    edges = reports.benchmark_edge_confidence(42)
    assert edges, "confidence_report.json should cover seed 42"
    sample = next(v for v in edges.values() if "bootstrap" in v and "refutation" in v)
    assert sample["bootstrap"]["confidence"] in {"high", "medium", "low"}
    assert sample["refutation"]["verdict"] in {"robust", "fragile", "inconclusive"}
    assert reports.benchmark_edge_confidence(7) == {}


def test_reports_missing_directory_degrades_to_none(monkeypatch, tmp_path):
    monkeypatch.setattr(reports, "evaluation_dir", lambda: tmp_path)
    assert reports.load_report("court_report") is None
    assert reports.benchmark_scoreboard() == {"court": None, "confidence": None}
    assert reports.benchmark_edge_confidence(42) == {}


def test_refute_edge_on_demand_is_cached_in_the_graph(sid):
    assert (
        client.post(
            f"/api/live/{sid}/refute", json={"source": "outage", "target": "deploy"}
        ).status_code
        == 404
    )
    graph = client.get(f"/api/live/{sid}?tail=0").json()["graph"]
    edge = next(e for e in graph["edges"] if e["kind"] == "directed")
    res = client.post(
        f"/api/live/{sid}/refute", json={"source": edge["source"], "target": edge["target"]}
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["verdict"] in {"robust", "fragile", "inconclusive"}
    assert body["source_of_result"] == "live" and body["graph_version"] == 1
    again = client.get(f"/api/live/{sid}?tail=0").json()["graph"]["edges"]
    cached = next(
        e for e in again if (e["source"], e["target"]) == (edge["source"], edge["target"])
    )
    assert cached["refutation"]["verdict"] == body["verdict"]


def test_narrative_is_grounded_in_session_facts(sid):
    quiet = client.get(f"/api/live/{sid}/narrative").json()
    assert quiet["mode"] == "mock" and quiet["severity"] == "ok"
    assert [s["title"] for s in quiet["sections"]] == [
        "What is happening",
        "Why (learned causal path)",
        "Recommended fix",
        "Model health",
    ]

    client.post(f"/api/live/{sid}/inject", json={"kind": "config_push", "magnitude": 1.0})
    client.post(f"/api/live/{sid}/step", json={"n": 20})
    hot = client.get(f"/api/live/{sid}/narrative").json()
    facts = hot["facts"]
    assert hot["severity"] == "critical" and "config push" in hot["headline"]
    assert facts["active_events"][0]["kind"] == "config_push"
    assert facts["paths"] and all(
        p[0] == "config_push" and p[-1] == "outage" for p in facts["paths"]
    )
    assert f"{facts['outage_share_hour'] * 100:.0f} %" in hot["sections"][0]["text"]
    assert "Run the Intervention Court" in hot["sections"][2]["text"]

    client.post(f"/api/live/{sid}/recommend", json={"horizon": 60, "judge": True})
    judged = client.get(f"/api/live/{sid}/narrative").json()
    assert (
        judged["facts"]["court"]["verdicts"]["causal"]["verdict"] in judged["sections"][2]["text"]
    )


def test_scoreboard_has_benchmark_and_session_results(sid):
    board = client.get(f"/api/scoreboard?sid={sid}").json()
    court = board["benchmark"]["court"]
    assert (court["total_incidents"], court["evaluated_incidents"], court["no_incident_count"]) == (
        40,
        36,
        4,
    )
    assert court["causal"]["prevention_rate"] >= court["naive"]["prevention_rate"]
    assert board["benchmark"]["confidence"]["drift"]["detected"] == 4
    live = board["session"]
    assert live["court_runs"] >= 1 and live["judged_runs"] >= 1
    assert sum(live["verdicts"]["causal"].values()) == live["judged_runs"]
    assert live["incidents"]["injected"] >= 1 and live["graph_score"]["f1"] > 0
    assert client.get("/api/scoreboard").json()["session"] is None
    assert client.get("/api/scoreboard?sid=nope").status_code == 404


def test_causal_paths_prefer_the_observed_mechanism():
    edges = [("a", "outage"), ("a", "m1"), ("m1", "m2"), ("m2", "outage"), ("b", "m3")]
    assert causal_paths(edges, ["a"]) == [["a", "outage"]]
    assert causal_paths(edges, ["a"], via=["m1", "m2"]) == [["a", "m1", "m2", "outage"]]
    assert causal_paths(edges, ["b"], via=["m3"]) == []


def test_narrate_all_clear_without_incidents():
    metrics = {"api_latency_ms": 60.0}
    out = narrate(
        {
            "time": 2000,
            "regime": None,
            "graph_version": 1,
            "outage_now": False,
            "outage_share_hour": 0.0,
            "active_events": [],
            "recent_events": [],
            "metrics_now": metrics,
            "metrics_normal": metrics,
            "metrics_spread": {"api_latency_ms": 5.0},
            "paths": [],
            "drift": None,
            "court": None,
        }
    )
    assert out["severity"] == "ok" and out["headline"].startswith("All clear")
