"""Grounded narration: deterministic mock text, the grounding check and the LLM fallback."""

import json

import pytest

from causaltwin.explain import check, check_narrative, explain, narrate
from causaltwin.explain.facts import abnormal_metrics, causal_paths, clock

NOW = {"cache_hit_rate": 0.51, "error_rate": 0.162, "api_latency_ms": 299.0, "cpu_util": 38.7}
NORMAL = {"cache_hit_rate": 0.92, "error_rate": 0.002, "api_latency_ms": 64.0, "cpu_util": 38.1}
SPREAD = {"cache_hit_rate": 0.01, "error_rate": 0.001, "api_latency_ms": 5.0, "cpu_util": 4.0}


def make_facts(incident: bool = True, court: bool = True) -> dict:
    event = {
        "kind": "config_push",
        "start": 1440,
        "end": 1500,
        "magnitude": 1.0,
        "label": "injected",
        "elapsed_min": 20,
        "remaining_min": 40,
        "ended_min_ago": 0,
    }
    now = NOW if incident else NORMAL
    facts = {
        "time": 1460,
        "clock": clock(1460),
        "regime": None,
        "graph_version": 1,
        "outage_now": incident,
        "outage_share_hour": 0.3167 if incident else 0.0,
        "active_events": [event] if incident else [],
        "recent_events": [],
        "metrics_now": now,
        "metrics_normal": NORMAL,
        "metrics_spread": SPREAD,
        "abnormal": abnormal_metrics(now, NORMAL, SPREAD),
        "paths": [["config_push", "cache_hit_rate", "error_rate", "outage"]] if incident else [],
        "drift": None,
        "court": None,
    }
    if incident and court:
        facts["court"] = {
            "time": 1460,
            "clock": clock(1460),
            "action": "revert the config push",
            "cost": 2.0,
            "risk_before": 0.45,
            "risk_after": 0.05,
            "naive_action": "warm the cache (hit rate) to 0.92",
            "verdicts": {
                "causal": {
                    "method": "causal",
                    "true_risk_before": 0.6667,
                    "true_risk_after": 0.0,
                    "verdict": "prevented",
                },
                "naive": {
                    "method": "naive",
                    "true_risk_before": 0.6667,
                    "true_risk_after": 0.6667,
                    "verdict": "trap",
                },
            },
        }
    return facts


# --- facts helpers -------------------------------------------------------------------------


def test_causal_paths_prefer_the_observed_mechanism():
    edges = [("a", "outage"), ("a", "m1"), ("m1", "m2"), ("m2", "outage"), ("b", "m3")]
    assert causal_paths(edges, ["a"]) == [["a", "outage"]]
    assert causal_paths(edges, ["a"], via=["m1", "m2"]) == [["a", "m1", "m2", "outage"]]
    assert causal_paths(edges, ["b"], via=["m3"]) == []


def test_abnormal_metrics_are_ranked_by_robust_deviation():
    assert abnormal_metrics(NOW, NORMAL, SPREAD) == [
        "error_rate",
        "api_latency_ms",
        "cache_hit_rate",
    ]
    assert abnormal_metrics(NORMAL, NORMAL, SPREAD) == []


# --- mock narrative ------------------------------------------------------------------------


def test_mock_narrative_is_deterministic_and_grounded():
    for facts in (make_facts(False), make_facts(court=False), make_facts()):
        first, second = narrate(facts), narrate(facts)
        assert first == second
        report = check_narrative(first, facts)
        assert report["grounded"], report
    full = narrate(make_facts())
    text = " ".join(s["text"] for s in full["sections"])
    assert full["severity"] == "critical" and "config push" in full["headline"]
    for expected in (
        "20 min in",
        "40 min left",
        "32 %",
        "16.2 %",
        "0.51",
        "299 ms",
        "45 % → 5 %",
        "67 % → 0 %",
        "Day 2 00:20",
    ):
        assert expected in text, expected


def test_quiet_narrative_needs_no_action():
    out = narrate(make_facts(incident=False))
    assert out["severity"] == "ok" and out["headline"].startswith("All clear")
    assert out["sections"][2]["text"] == "No action needed."


# --- grounding check -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "bad"),
    [
        ("Risk fell to 47 %.", "47%"),
        ("API latency reached 350 ms.", "350"),
        ("At Day 3 10:00 the pool grew.", "Day 3 10:00"),
        ("Graph v7 is live.", "v7"),
    ],
)
def test_check_flags_numbers_not_in_the_facts(sentence, bad):
    report = check(sentence, make_facts())
    assert not report["grounded"] and bad in report["unsupported_numbers"]


def test_check_flags_variables_the_facts_never_mention():
    report = check("Memory pressure and the GC pause caused it.", make_facts())
    assert not report["grounded"]
    assert set(report["unsupported_terms"]) == {"memory", "gc pause"}


def test_check_accepts_fact_values_at_written_precision():
    facts = make_facts()
    ok = (
        "Error rate 16.2 % (normal 0.2 %); cache hit rate 0.51; outage in 32 % of the last "
        "hour; cost 2.00; magnitude 1.00; Graph v1 at Day 2 00:20."
    )
    assert check(ok, facts)["grounded"], check(ok, facts)


# --- LLM rephrasing ------------------------------------------------------------------------


def reply_with(payload: dict):
    calls = []

    def transport(url, headers, body):
        calls.append((url, headers, body))
        return {"choices": [{"message": {"content": json.dumps(payload)}}]}

    return transport, calls


def rephrased(facts: dict, change=None) -> dict:
    draft = narrate(facts)
    out = {"headline": draft["headline"], "sections": [dict(s) for s in draft["sections"]]}
    out["sections"][0]["text"] = "Right now: " + out["sections"][0]["text"]
    if change:
        change(out)
    return out


LLM = {"provider": "https://llm.example/v1/", "api_key": "test-key", "model": "test-model"}


def test_llm_mode_uses_a_grounded_rephrasing():
    facts = make_facts()
    transport, calls = reply_with(rephrased(facts))
    out = explain(facts, mode="llm", transport=transport, **LLM)
    assert out["mode"] == "llm" and out["fallback_reason"] is None
    assert out["sections"][0]["text"].startswith("Right now:") and out["grounding"]["grounded"]
    url, headers, body = calls[0]
    assert url == "https://llm.example/v1/chat/completions"
    assert headers["Authorization"] == "Bearer test-key" and body["model"] == "test-model"
    sent = json.loads(body["messages"][1]["content"])
    assert sent["facts"]["court"]["action"] == "revert the config push"
    assert body["temperature"] == 0


def test_llm_reply_with_invented_numbers_falls_back_to_mock():
    facts = make_facts()

    def invent(out):
        out["sections"][2]["text"] += " Risk will drop to 3 % within 12 minutes."

    out = explain(facts, mode="llm", transport=reply_with(rephrased(facts, invent))[0], **LLM)
    assert out["mode"] == "mock" and "not grounded" in out["fallback_reason"]
    assert out == explain(facts) | {
        "requested_mode": "llm",
        "fallback_reason": out["fallback_reason"],
    }


def test_llm_reply_that_changes_sections_or_fails_falls_back():
    facts = make_facts()

    def drop(out):
        out["sections"] = out["sections"][:2]

    out = explain(facts, mode="llm", transport=reply_with(rephrased(facts, drop))[0], **LLM)
    assert out["mode"] == "mock" and "section titles" in out["fallback_reason"]

    def broken(url, headers, body):
        raise TimeoutError("no answer")

    out = explain(facts, mode="llm", transport=broken, **LLM)
    assert out["mode"] == "mock" and "TimeoutError" in out["fallback_reason"]
    assert out["grounding"]["grounded"]


def test_llm_mode_without_configuration_never_calls_out():
    transport, calls = reply_with({})
    out = explain(make_facts(), mode="llm", transport=transport, provider="", api_key="", model="")
    assert out["mode"] == "mock" and "not all set" in out["fallback_reason"] and not calls
    assert explain(make_facts())["requested_mode"] == "mock"
