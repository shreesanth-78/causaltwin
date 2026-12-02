import numpy as np
import pandas as pd
import pytest

from causaltwin.discovery import (
    DiscoveredGraph,
    DiscoveryConfig,
    Link,
    benchmark_frame,
    discover,
    edge_allowed,
    evaluate_graph,
    granger_links,
    lag_asymmetry,
    orient_undirected,
    pc_links,
    pcmciplus_links,
    prf,
    run_benchmark,
    tigramite_link_assumptions,
)
from causaltwin.discovery.windowed import _aggregate, event_regime_segments
from causaltwin.ingest import CausalFrame
from causaltwin.simulator import EDGES, VARIABLE_NAMES

ROLES = {"z": "metric", "x": "metric", "y": "metric", "e": "event", "o": "outcome"}


def toy_frame(n: int = 1500, seed: int = 0) -> CausalFrame:
    """e -> x (lag 0), z -> x (lag 0), z -> y (lag 0), x -> y (lag 1), y -> o (lag 0)."""
    rng = np.random.default_rng(seed)
    e = np.zeros(n)
    for start in range(100, n, 300):
        e[start : start + 60] = 1.0
    z = np.zeros(n)
    x = np.zeros(n)
    y = np.zeros(n)
    for t in range(n):
        z[t] = (0.5 * z[t - 1] if t else 0) + rng.normal()
        x[t] = 0.8 * z[t] + 2.0 * e[t] + rng.normal()
        y[t] = 0.7 * z[t] + (0.9 * x[t - 1] if t else 0) + rng.normal()
    o = (y > 2.5).astype(float)
    df = pd.DataFrame({"z": z, "x": x, "y": y, "e": e, "o": o})
    df.index.name = "minute"
    return CausalFrame(df, ("z", "x", "y"), ("e",), "o")


TOY_TRUTH = [("e", "x", 0), ("z", "x", 0), ("z", "y", 0), ("x", "y", 1), ("y", "o", 0)]


@pytest.fixture(scope="module")
def toy():
    return toy_frame()


# --- constraints -------------------------------------------------------------------------


def test_edge_allowed_roles():
    assert edge_allowed("e", "x", ROLES)
    assert not edge_allowed("x", "e", ROLES)
    assert not edge_allowed("o", "x", ROLES)
    assert edge_allowed("x", "o", ROLES)
    assert edge_allowed("e", "e", ROLES)  # own past


def test_link_assumptions_encode_roles_consistently():
    names = list(ROLES)
    la = tigramite_link_assumptions(names, ROLES, 0, 2)
    idx = {n: i for i, n in enumerate(names)}
    # Nothing but its own past points into an event.
    assert set(la[idx["e"]]) <= {(idx["e"], -1), (idx["e"], -2)} | {
        (i, 0) for i in range(len(names))
    }
    assert all(v == "<?-" for (i, lag), v in la[idx["e"]].items() if lag == 0)
    # The outcome never appears as a lagged parent of another variable.
    for j, links in la.items():
        if j != idx["o"]:
            assert not any(i == idx["o"] and lag < 0 for i, lag in links)
    # Contemporaneous marks are mirror images.
    mirror = {"o?o": "o?o", "-?>": "<?-", "<?-": "-?>"}
    for j, links in la.items():
        for (i, lag), mark in links.items():
            if lag == 0:
                assert la[i][(j, 0)] == mirror[mark]


# --- evaluation --------------------------------------------------------------------------


def truth_graph(edges=EDGES) -> DiscoveredGraph:
    return DiscoveredGraph(tuple(VARIABLE_NAMES), [Link(p, c, lag) for p, c, lag in edges], "truth")


def test_truth_scores_perfectly():
    ev = evaluate_graph(truth_graph())
    assert ev.f1 == ev.skeleton.f1 == ev.lagged.f1 == 1.0
    assert ev.shd == 0 and ev.orientation_accuracy == 1.0
    assert ev.confounders[0].recovered
    assert ev.to_dict()["f1"] == 1.0


def test_metrics_for_known_errors():
    edges = [e for e in EDGES if e[:2] != ("cpu_util", "api_latency_ms")]  # 1 missing
    links = [Link(p, c, lag) for p, c, lag in edges if (p, c) != ("deploy", "memory_util")]
    links.append(Link("memory_util", "deploy", 0))  # reversed
    links = [lk for lk in links if (lk.source, lk.target) != ("error_rate", "outage")]
    links.append(Link("error_rate", "outage", 0, "undirected"))  # unoriented
    links.append(Link("cpu_util", "db_connections", 0))  # extra, spurious sibling
    links.append(Link("api_latency_ms", "traffic_rps", 1))  # extra, into confounder
    ev = evaluate_graph(DiscoveredGraph(tuple(VARIABLE_NAMES), links, "t"))
    assert ev.missing == (("cpu_util", "api_latency_ms"),)
    assert set(ev.misoriented) == {("deploy", "memory_util"), ("error_rate", "outage")}
    assert set(ev.extra) == {("cpu_util", "db_connections"), ("api_latency_ms", "traffic_rps")}
    assert ev.shd == 5
    assert ev.directed.tp == 15 and ev.directed.fn == 3 and ev.directed.fp == 3
    # api_latency_ms -> traffic_rps reverses a true adjacency: a directed FP, not a skeleton FP.
    assert ev.skeleton.tp == 17 and ev.skeleton.fp == 1
    assert ev.orientation_accuracy == pytest.approx(15 / 17, abs=1e-4)
    conf = ev.confounders[0]
    assert conf.spurious_sibling_edges == (("cpu_util", "db_connections"),)
    assert conf.reversed_into_confounder == ("api_latency_ms",)
    assert not conf.recovered


def test_prf_edge_cases():
    assert prf(set(), set()).f1 == 0.0
    r = prf({1, 2, 3}, {2, 3, 4, 5})
    assert (r.tp, r.fp, r.fn) == (2, 1, 2)
    assert r.precision == pytest.approx(0.6667, abs=1e-4) and r.recall == 0.5


def test_link_validation():
    with pytest.raises(ValueError):
        Link("a", "b", 1, "undirected")
    with pytest.raises(ValueError):
        Link("a", "b", -1)


# --- aggregation and orientation ---------------------------------------------------------


def test_aggregate_support_and_majority_orientation():
    cols = {"a", "b", "c"}
    w1 = (cols, [Link("a", "b", 1), Link("a", "c", 0), Link("b", "c", 0, "undirected")])
    w2 = (cols, [Link("a", "b", 1), Link("a", "c", 0), Link("c", "b", 0)])
    w3 = (cols, [Link("c", "a", 0)])
    w4 = ({"a", "b"}, [])  # c constant here: not eligible for pairs with c
    out = {
        (lk.source, lk.target, lk.lag, lk.kind): lk.support
        for lk in _aggregate([[w1, w2, w3, w4]], 0.5)
    }
    assert out[("a", "b", 1, "directed")] == 0.5
    assert out[("a", "c", 0, "directed")] == 1.0  # 2 of 3 votes say a -> c
    assert out[("b", "c", 0, "undirected")] == pytest.approx(2 / 3)  # tie -> undirected
    # A second group (event regimes) can rescue a link the first one rejects.
    rescued = _aggregate([[w3, w4, w4], [w3]], 0.5)
    assert any(lk.pair == frozenset("ac") for lk in rescued)


def test_orientation_by_event_ancestry_then_lag_asymmetry(toy):
    df, _ = toy.for_discovery()
    links = [Link("e", "x", 0), Link("x", "y", 0, "undirected")]
    out, counts = orient_undirected(links, df, ROLES)
    assert Link("x", "y", 0, "directed") in [Link(lk.source, lk.target, 0) for lk in out]
    assert counts["events"] == 1
    out, counts = orient_undirected([Link("y", "x", 0, "undirected")], df, ROLES)
    assert (out[0].source, out[0].target) == ("x", "y") and counts["lag"] == 1
    assert lag_asymmetry(df, "x", "y") > 0


def test_event_regime_segments(toy):
    segs = event_regime_segments(toy, pre=10, post=20)
    assert segs[0] == (90, 180)
    assert len(segs) == 5
    assert event_regime_segments(toy, pre=200, post=200)[0] == (0, len(toy))  # merged


# --- methods on a known SCM ---------------------------------------------------------------


def toy_eval(graph):
    return evaluate_graph(graph, TOY_TRUTH, confounders=("z",))


def test_pcmciplus_recovers_toy_scm(toy):
    df, _ = toy.for_discovery(log_skewed=False)
    links = pcmciplus_links(df, ROLES, tau_max=1, pc_alpha=0.01)
    graph = DiscoveredGraph(toy.columns, links, "pcmciplus")
    ev = toy_eval(graph)
    assert ev.skeleton.recall == 1.0
    assert ("x", "y", 1) in graph.lagged_triples()
    assert ev.confounders[0].spurious_sibling_edges == ()
    assert all(lk.target != "e" for lk in graph.cross_links())
    assert all(lk.source != "o" for lk in graph.cross_links())


def test_pc_baseline_finds_lagged_edge(toy):
    df, _ = toy.for_discovery(log_skewed=False)
    links = pc_links(df, ROLES, tau_max=1, alpha=0.01)
    assert any((lk.source, lk.target, lk.lag) == ("x", "y", 1) for lk in links)
    assert all(lk.target != "e" or lk.source == "e" for lk in links)


def test_granger_baseline_finds_lagged_edge_only(toy):
    df, _ = toy.for_discovery(log_skewed=False)
    links = granger_links(df, ROLES, tau_max=2, alpha=0.01)
    assert ("x", "y") in {(lk.source, lk.target) for lk in links}
    assert all(lk.lag >= 1 for lk in links)
    assert all(lk.target != "e" for lk in links)


def test_config_validation():
    with pytest.raises(ValueError):
        DiscoveryConfig(method="magic")
    with pytest.raises(ValueError):
        DiscoveryConfig(min_support=0)
    with pytest.raises(ValueError):
        DiscoveryConfig(tau_max=0)


@pytest.mark.parametrize("method", ["pcmciplus", "pc", "granger"])
def test_discover_end_to_end_on_toy(toy, method):
    graph = discover(toy, DiscoveryConfig(method=method, window=750, step=375, log_skewed=False))
    assert graph.n_windows == 3
    assert ("x", "y") in graph.directed_summary()
    assert graph.to_dict()["method"] == method
    assert graph.to_networkx().number_of_nodes() == len(toy.columns)


# --- integration on the simulator benchmark -----------------------------------------------


@pytest.fixture(scope="module")
def benchmark():
    return run_benchmark(("pcmciplus",), frame=benchmark_frame(42))["pcmciplus"]


def test_benchmark_headline_f1(benchmark):
    """Pins the documented Phase 2 result (methodology section 2.6)."""
    ev = benchmark.evaluation
    assert ev.f1 >= 0.65
    assert ev.orientation_accuracy >= 0.9
    conf = ev.confounders[0]
    assert conf.spurious_sibling_edges == () and conf.reversed_into_confounder == ()
    assert conf.child_recall >= 0.5


def test_benchmark_respects_background_knowledge(benchmark):
    for lk in benchmark.graph.cross_links():
        assert lk.target not in ("deploy", "config_push", "traffic_spike")
        assert lk.source != "outage"


def test_discovery_is_deterministic():
    frame = benchmark_frame(42, n_steps=1440, n_events=6)
    cfg = DiscoveryConfig(window=None)
    a, b = discover(frame, cfg), discover(frame, cfg)
    assert a.to_dict() == b.to_dict()
    assert benchmark_frame(5, 600, 3).data.equals(benchmark_frame(5, 600, 3).data)
