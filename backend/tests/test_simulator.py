import re
from pathlib import Path

import networkx as nx
import numpy as np
import pytest

from causaltwin.config import get_settings
from causaltwin.simulator import (
    CONFOUNDERS,
    EDGES,
    EVENT_VARIABLES,
    OUTCOME,
    SCENARIOS,
    VARIABLE_NAMES,
    Event,
    Intervention,
    Scenario,
    descendants,
    do,
    estimate_outage_probability,
    evaluation_order,
    ground_truth_graph,
    intervened_graph,
    intervention_effect,
    mutilated_graph,
    parents,
    random_scenario,
    simulate,
)

METHODOLOGY = Path(__file__).resolve().parents[2] / "docs" / "methodology.md"

# Values far from normal operation, so every direct child visibly reacts.
STRESS = {
    "traffic_spike": 1.0,
    "deploy": 1.0,
    "config_push": 1.0,
    "traffic_rps": 1500.0,
    "cpu_util": 100.0,
    "memory_util": 95.0,
    "gc_pause_ms": 300.0,
    "cache_hit_rate": 0.2,
    "db_connections": 100.0,
    "db_latency_ms": 400.0,
    "api_latency_ms": 2000.0,
    "error_rate": 0.5,
    "outage": 1.0,
}


@pytest.fixture(scope="module")
def baseline_obs():
    return simulate(SCENARIOS["baseline"], seed=7)


# --- determinism -------------------------------------------------------------------------


def test_same_seed_is_bit_identical():
    a = simulate(SCENARIOS["compound"], seed=123, n_runs=3)
    b = simulate(SCENARIOS["compound"], seed=123, n_runs=3)
    for name in VARIABLE_NAMES:
        np.testing.assert_array_equal(a.data[name], b.data[name])


def test_different_seeds_differ():
    a = simulate(SCENARIOS["baseline"], seed=1)
    b = simulate(SCENARIOS["baseline"], seed=2)
    assert not np.array_equal(a.data["traffic_rps"], b.data["traffic_rps"])


def test_run_does_not_depend_on_batch_size():
    single = simulate(SCENARIOS["bad_deploy"], seed=5, n_runs=1)
    batch = simulate(SCENARIOS["bad_deploy"], seed=5, n_runs=4)
    for name in VARIABLE_NAMES:
        np.testing.assert_array_equal(single.data[name][0], batch.data[name][0])
    assert not np.array_equal(batch.data["cpu_util"][0], batch.data["cpu_util"][1])


def test_default_seed_comes_from_settings():
    default = simulate(SCENARIOS["baseline"])
    explicit = simulate(SCENARIOS["baseline"], seed=get_settings().random_seed)
    assert default.seed == get_settings().random_seed
    np.testing.assert_array_equal(default.data["api_latency_ms"], explicit.data["api_latency_ms"])


def test_random_scenario_is_reproducible():
    assert random_scenario(9) == random_scenario(9)
    assert random_scenario(9) != random_scenario(10)
    for ev in random_scenario(9).events:
        assert ev.kind in EVENT_VARIABLES


# --- ground-truth structure --------------------------------------------------------------


def test_graph_is_a_dag_over_all_variables():
    g = ground_truth_graph()
    assert set(g.nodes) == set(VARIABLE_NAMES)
    assert 8 <= len([n for n in VARIABLE_NAMES if n not in EVENT_VARIABLES]) <= 10
    assert nx.is_directed_acyclic_graph(g)
    assert g.number_of_edges() == len(EDGES)


def test_events_are_exogenous_roots_and_reach_outage():
    g = ground_truth_graph()
    for ev in EVENT_VARIABLES:
        assert g.in_degree(ev) == 0
        assert OUTCOME in nx.descendants(g, ev)
    assert g.out_degree(OUTCOME) == 0


def test_traffic_is_an_observed_confounder():
    g = ground_truth_graph()
    (traffic,) = CONFOUNDERS
    # Common cause of CPU and API latency, with a direct edge to latency as well.
    assert g.has_edge(traffic, "cpu_util") and g.has_edge(traffic, "api_latency_ms")
    assert g.has_edge("cpu_util", "api_latency_ms")
    # ...and of the DB path that drives errors.
    assert {"db_connections", "error_rate", OUTCOME} <= nx.descendants(g, traffic)


def test_lagged_edges():
    assert ("memory_util", 1) in parents("gc_pause_ms")
    assert ("db_connections", 1) in parents("db_latency_ms")
    assert ("db_latency_ms", 1) in parents("api_latency_ms")


def test_evaluation_order_respects_contemporaneous_edges():
    pos = {n: i for i, n in enumerate(evaluation_order())}
    for p, c, lag in EDGES:
        if lag == 0:
            assert pos[p] < pos[c], (p, c)


def test_documented_edges_match_code():
    text = METHODOLOGY.read_text(encoding="utf-8")
    block = text.split("### 1.3")[1].split("```")[1]
    documented = {
        (p, c, int(lag))
        for p, c, lag in re.findall(r"^(\w+)\s+→\s+(\w+)\s+\[(\d)\]", block, flags=re.M)
    }
    assert documented == set(EDGES)


# --- behaviour ---------------------------------------------------------------------------


def test_outage_rule_is_exact():
    res = simulate(SCENARIOS["compound"], seed=3, n_runs=2)
    expected = (res.data["error_rate"] > 0.05) | (res.data["api_latency_ms"] > 500)
    np.testing.assert_array_equal(res.data["outage"].astype(bool), expected)


def test_baseline_has_no_outages_and_sane_ranges(baseline_obs):
    df = baseline_obs.to_frame()
    assert df["outage"].sum() == 0
    assert df["cache_hit_rate"].between(0, 1).all()
    assert df["cpu_util"].between(0, 100).all()
    assert 300 < df["traffic_rps"].mean() < 500


@pytest.mark.parametrize("name", ["bad_deploy", "config_push", "traffic_spike", "compound"])
def test_each_incident_causes_outages_inside_its_window(name):
    sc = SCENARIOS[name]
    res = simulate(sc, seed=42, n_runs=10)
    start, end = sc.incident_window
    assert res.outage_probability(sc.incident_window) > 0.1
    assert res.data["outage"][:, :start].sum() == 0


def test_event_series_and_log():
    sc = Scenario(
        "t",
        (Event("deploy", 10, 20, 0.5), Event("deploy", 15, 25, 1.0, "second")),
        n_steps=40,
    )
    s = sc.event_series()["deploy"]
    assert s[9] == 0 and s[10] == 0.5 and s[15] == 1.0 and s[24] == 1.0 and s[25] == 0
    log = simulate(sc, seed=0).event_log()
    assert list(log["kind"]) == ["deploy", "deploy"]
    assert list(log.columns) == ["kind", "start", "end", "magnitude", "label"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"kind": "reboot", "start": 0, "end": 5},
        {"kind": "deploy", "start": 5, "end": 5},
        {"kind": "deploy", "start": 0, "end": 5, "magnitude": 1.5},
    ],
)
def test_invalid_events_rejected(kwargs):
    with pytest.raises(ValueError):
        Event(**kwargs)


# --- do() interventions ------------------------------------------------------------------


@pytest.mark.parametrize("variable", [v for v in VARIABLE_NAMES if v != OUTCOME])
def test_do_changes_only_descendants(variable, baseline_obs):
    """Graph/equation consistency: do(X) leaves every non-descendant bit-identical and
    changes every direct child."""
    intv = do("baseline", {variable: STRESS[variable]}, seed=7)
    np.testing.assert_array_equal(intv.data[variable], STRESS[variable])
    desc = descendants(variable)
    for name in VARIABLE_NAMES:
        if name == variable:
            continue
        changed = not np.array_equal(intv.data[name], baseline_obs.data[name])
        if name not in desc:
            assert not changed, f"do({variable}) changed non-descendant {name}"
    for child in ground_truth_graph().successors(variable):
        assert not np.array_equal(intv.data[child], baseline_obs.data[child]), child


def test_do_severs_incoming_edges():
    # Under do(cpu_util=50) a bad deploy and a traffic spike no longer move CPU at all.
    for sc in ("bad_deploy", "traffic_spike"):
        res = do(sc, {"cpu_util": 50.0}, seed=1)
        assert np.all(res.data["cpu_util"] == 50.0)
    g = mutilated_graph(["cpu_util"])
    assert g.in_degree("cpu_util") == 0
    assert g.has_edge("cpu_util", "api_latency_ms")
    assert set(intervened_graph({"cpu_util": 50}).edges) == set(g.edges)
    assert ground_truth_graph().in_degree("cpu_util") == 2


def test_windowed_do_propagates_forward_through_lags():
    obs = simulate(SCENARIOS["baseline"], seed=11)
    res = do("baseline", [Intervention("memory_util", 95.0, start=100, end=200)], seed=11)
    mem, gc = res.data["memory_util"][0], res.data["gc_pause_ms"][0]
    obs_mem, obs_gc = obs.data["memory_util"][0], obs.data["gc_pause_ms"][0]
    np.testing.assert_array_equal(mem[:100], obs_mem[:100])
    assert np.all(mem[100:200] == 95.0)
    # memory -> gc has lag 1: gc at t=100 still sees the observational memory at t=99.
    assert gc[100] == obs_gc[100]
    assert gc[101] > obs_gc[101] + 100
    # After the window memory follows its equation again and decays back towards baseline.
    assert mem[200] < 95.0 and mem[-1] < 60


def test_do_rejects_unknown_variable():
    with pytest.raises(KeyError):
        Intervention("not_a_metric", 1.0)


def test_root_cause_fix_removes_outages():
    eff = intervention_effect("bad_deploy", {"deploy": 0}, seed=42, n_runs=20)
    assert eff.p_outage_observed > 0.15
    assert eff.p_outage_intervened == 0.0
    assert eff.relative_reduction == pytest.approx(1.0)


def test_downstream_capacity_fix_works_for_db_bound_incident():
    eff = intervention_effect("config_push", {"db_connections": 60}, seed=42, n_runs=20)
    assert eff.p_outage_observed > 0.5
    assert eff.p_outage_intervened < 0.05


def test_confounded_fix_does_not_help_traffic_spike():
    """CPU correlates with the spike's outages only through traffic; scaling it barely helps."""
    eff = intervention_effect("traffic_spike", {"cpu_util": 50}, seed=42, n_runs=20)
    assert eff.p_outage_observed > 0.5
    assert eff.p_outage_intervened > 0.9 * eff.p_outage_observed


def test_estimate_outage_probability_uses_incident_window():
    p_win = estimate_outage_probability("config_push", seed=42, n_runs=5)
    p_all = estimate_outage_probability("config_push", seed=42, n_runs=5, window=(0, 1440))
    assert p_win > p_all > 0
    assert estimate_outage_probability("config_push", {"config_push": 0}, 42, 5) == 0.0
