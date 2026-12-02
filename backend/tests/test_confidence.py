import numpy as np
import pandas as pd
import pytest

from causaltwin.confidence import (
    DriftDetector,
    EdgeStability,
    ModelEnsemble,
    bootstrap_stability,
    edge_dataset,
    effect_interval,
    monitor,
    one_step_residuals,
    refute_edge,
    refute_graph,
    subsample_windows,
)
from causaltwin.confidence.drift import refine_change_point
from causaltwin.discovery import DiscoveredGraph, DiscoveryConfig, Link, benchmark_frame
from causaltwin.ingest import CausalFrame, from_simulation
from causaltwin.model import StructuralModel
from causaltwin.simulator import (
    EDGES,
    REGIME_SHIFTS,
    SELF_LAGS,
    VARIABLE_NAMES,
    random_scenario,
    simulate,
    truth_edges,
)

TRUTH = list(EDGES) + [(v, v, 1) for v in SELF_LAGS]

# e -> x (0), z -> x (0), z -> y (0), x -> y (1), y -> o (0), x self-lag
TOY = [("e", "x", 0), ("z", "x", 0), ("z", "y", 0), ("x", "y", 1), ("y", "o", 0), ("x", "x", 1)]
ROLES_FRAME = (("z", "x", "y"), ("e",), "o")


def toy_frame(n: int = 1500, seed: int = 0, fire_event: bool = True) -> CausalFrame:
    rng = np.random.default_rng(seed)
    e = np.zeros(n)
    if fire_event:
        for s in range(100, n, 300):
            e[s : s + 60] = 1.0
    z = rng.normal(size=n)
    x = np.zeros(n)
    y = np.zeros(n)
    for t in range(n):
        x[t] = (0.5 * x[t - 1] if t else 0) + 0.8 * z[t] + 2.0 * e[t] + 0.3 * rng.normal()
        y[t] = 0.7 * z[t] + (1.5 * x[t - 1] if t else 0) + 0.3 * rng.normal()
    o = (y > 4.0).astype(float)
    df = pd.DataFrame({"z": z, "x": x, "y": y, "e": e, "o": o})
    return CausalFrame(df, *ROLES_FRAME)


def toy_graph(edges=TOY) -> DiscoveredGraph:
    return DiscoveredGraph(
        ("z", "x", "y", "e", "o"), [Link(p, c, lag) for p, c, lag in edges], "truth"
    )


@pytest.fixture(scope="module")
def toy():
    return toy_frame()


# --- bootstrap stability ----------------------------------------------------------------


def test_subsample_windows_are_contiguous_and_seeded():
    w = subsample_windows(1000, 5, 0.6, seed=3)
    assert w == subsample_windows(1000, 5, 0.6, seed=3) != subsample_windows(1000, 5, 0.6, 4)
    assert all(b - a == 600 and 0 <= a and b <= 1000 for a, b in w)
    with pytest.raises(ValueError):
        subsample_windows(100, 0, 0.5, 1)
    with pytest.raises(ValueError):
        subsample_windows(100, 3, 0.0, 1)


def test_confidence_bands():
    assert EdgeStability("a", "b", 0, 0.9, 0.9, True).confidence == "high"
    assert EdgeStability("a", "b", 0, 0.9, 0.6, True).confidence == "medium"
    assert EdgeStability("a", "b", 0, 0.5, 1.0, True).confidence == "medium"
    assert EdgeStability("a", "b", 0, 0.3, 1.0, True).confidence == "low"


def test_bootstrap_stability_scores_true_edges_high(toy):
    graph = toy_graph(TOY + [("e", "y", 0)])  # e -> y is spurious
    cfg = DiscoveryConfig(log_skewed=False, alpha=0.01)
    rep = bootstrap_stability(toy, graph, cfg, n_boot=4, fraction=0.6, seed=1)
    xy = rep.for_edge("x", "y")
    assert xy.stability == 1.0 and xy.direction_agreement == 1.0 and xy.confidence == "high"
    assert xy.lag_mode == 1 and xy.in_graph
    spurious = rep.for_edge("e", "y")
    assert spurious is not None and spurious.in_graph and spurious.stability < 0.5
    cal = rep.calibration(TOY)
    assert sum(b["n"] for b in cal.values()) == len(rep.graph_edges())
    assert cal["high"]["precision"] == 1.0
    again = bootstrap_stability(toy, graph, cfg, n_boot=4, fraction=0.6, seed=1)
    assert again.to_dict() == rep.to_dict()


# --- effect intervals ----------------------------------------------------------------------


@pytest.fixture(scope="module")
def toy_model(toy):
    return StructuralModel.fit(toy, TOY, "linear", seed=1)


@pytest.fixture(scope="module")
def toy_ensemble(toy):
    return ModelEnsemble.fit(toy, TOY, k=4, fraction=0.8, regressor="linear", seed=1)


def test_ensemble_members_differ_but_are_reproducible(toy, toy_ensemble):
    assert len(toy_ensemble.members) == 4
    coefs = [m.nodes["y"].estimator.coef_.tolist() for m in toy_ensemble.members]
    assert len({tuple(c) for c in coefs}) == 4
    again = ModelEnsemble.fit(toy, TOY, k=4, fraction=0.8, regressor="linear", seed=1)
    assert again.subsamples == toy_ensemble.subsamples
    with pytest.raises(ValueError):
        ModelEnsemble.fit(toy, TOY, k=1)


def test_effect_interval_contains_point_and_flags_significance(toy, toy_model, toy_ensemble):
    window = (700, 760)
    strong = effect_interval(toy_model, toy_ensemble, toy, {"x": -2.0}, window, n_runs=10)
    assert strong.lower <= strong.effect <= strong.upper
    assert strong.p_do_lower <= strong.p_do <= strong.p_do_upper
    assert strong.effect > 0.1 and strong.significant
    null = effect_interval(toy_model, toy_ensemble, toy, {"z": 0.0}, (130, 140), n_runs=10)
    assert len(null.member_effects) == 4 and null.upper >= null.lower
    wide = effect_interval(toy_model, toy_ensemble, toy, {"x": -2.0}, window, n_runs=10, level=0.99)
    assert (wide.upper - wide.lower) >= (strong.upper - strong.lower)
    with pytest.raises(ValueError):
        effect_interval(toy_model, toy_ensemble, toy, {"x": 0.0}, window, level=0.5)
    d = strong.to_dict()
    assert d["significant"] and len(d["effect_interval"]) == 2


# --- refutation ----------------------------------------------------------------------------


def test_edge_dataset_aligns_lags_and_confounders(toy):
    df, common = edge_dataset(toy, toy_graph(), "x", "y", 1)
    # parents of y other than x[t-1]: z[t]; parents of x (relative to t-1): e, z at t-1,
    # x at t-2; plus y[t-1].
    assert set(common) == {"z__lag0", "e__lag1", "z__lag1", "x__lag2", "y__lag1"}
    assert len(df) == len(toy) - 2
    assert abs(df["treatment"].mean()) < 1e-9 and abs(df["treatment"].std(ddof=0) - 1) < 1e-9


def test_true_edge_is_robust(toy):
    r = refute_edge(toy, toy_graph(), "x", "y", 1, seed=1, num_simulations=10)
    assert r.verdict == "robust", r.to_dict()
    assert r.estimate > 0.5
    assert {t.name for t in r.tests} == {"placebo_treatment", "random_common_cause", "data_subset"}
    placebo = next(t for t in r.tests if t.name == "placebo_treatment")
    assert abs(placebo.new_effect) < 0.1 * r.estimate


def test_null_edge_is_inconclusive_not_failed(toy):
    # y has no effect on z at all; with z's own lag as a confounder the estimate is ~0.
    graph = toy_graph(TOY + [("y", "z", 1)])
    r = refute_edge(toy, graph, "y", "z", 1, seed=1, num_simulations=5)
    assert r.verdict == "inconclusive" and "no detectable effect" in r.reason


def test_constant_treatment_and_unknown_variable_are_inconclusive():
    quiet = toy_frame(fire_event=False)
    r = refute_edge(quiet, toy_graph(), "e", "x", 0, seed=1, num_simulations=5)
    assert r.verdict == "inconclusive" and "constant" in r.reason
    r2 = refute_edge(quiet, toy_graph(), "nope", "x", 0, seed=1)
    assert r2.verdict == "inconclusive"


def test_refute_graph_covers_every_directed_edge(toy):
    rep = refute_graph(toy, toy_graph(), seed=1, num_simulations=5)
    assert {(e.source, e.target) for e in rep.edges} == {(p, c) for p, c, _ in TOY if p != c}
    assert sum(rep.counts().values()) == len(rep.edges)
    split = rep.against_truth(TOY)
    assert split["true_edges"]["n"] == len(rep.edges) and split["false_edges"]["n"] == 0


# --- regime shifts and drift ---------------------------------------------------------------


def test_regime_switch_and_truth_edges():
    b = REGIME_SHIFTS["cache_bypass_cpu_db"]
    after = set(truth_edges(b))
    assert after - set(EDGES) == {("cpu_util", "db_connections", 0)}
    assert set(EDGES) - after == {("config_push", "cache_hit_rate", 0)}
    assert truth_edges() == tuple(EDGES)
    sc = random_scenario(3, 1200, 4)
    plain, shifted = simulate(sc, 3), simulate(sc, 3, regimes=[(600, b)])
    for v in VARIABLE_NAMES:
        np.testing.assert_array_equal(plain.data[v][:, :600], shifted.data[v][:, :600])
    assert (
        shifted.data["db_connections"][0, 700:].mean()
        > plain.data["db_connections"][0, 700:].mean() + 5
    )
    with pytest.raises(ValueError):
        simulate(sc, 3, regimes=[(-1, b)])


def test_refine_change_point_finds_mean_shift():
    r = np.concatenate([np.zeros(300), np.full(200, 3.0)]) + np.random.default_rng(0).normal(
        0, 0.3, 500
    )
    assert abs(refine_change_point(r, 0, 500, 0) - 300) <= 3
    assert abs(refine_change_point(r, 100, 500, 0) - 300) <= 3


@pytest.fixture(scope="module")
def sim_model():
    train = benchmark_frame(42, n_steps=4320, n_events=12)
    # gbm_linear, as in the real pipeline: a linear model cannot fit the error-rate
    # threshold, so its residuals jump in every incident and would cause false alarms.
    return StructuralModel.fit(train, TRUTH, "gbm_linear", seed=42)


def drift_stream(shift: bool, seed: int = 7, n: int = 4320, switch: int = 2160) -> CausalFrame:
    regimes = [(switch, REGIME_SHIFTS["cache_bypass_cpu_db"])] if shift else []
    return from_simulation(simulate(random_scenario(seed, n, 10), seed, regimes=regimes))


def test_one_step_residuals_are_centred_on_training_like_data(sim_model):
    stream = drift_stream(False)
    resid = one_step_residuals(sim_model, stream.data)
    assert "outage" not in resid
    assert abs(np.median(resid["db_connections"])) < 1.0
    assert len(resid["db_connections"]) == len(stream) - sim_model.max_lag


def test_drift_detected_localised_and_relearned(sim_model):
    graph = DiscoveredGraph(
        tuple(VARIABLE_NAMES), [Link(p, c, lag) for p, c, lag in EDGES], "truth"
    )
    rep = monitor(
        sim_model,
        graph,
        drift_stream(True),
        min_relearn=1440,
        regressor="linear",
        truth_after=truth_edges(REGIME_SHIFTS["cache_bypass_cpu_db"]),
        true_change_point=2160,
    )
    assert rep.status == "relearned"
    assert abs(rep.scan.change_point - 2160) <= 60
    assert "db_connections" in rep.scan.changed_nodes
    assert rep.detection_delay is not None and 0 < rep.detection_delay <= 1080
    assert rep.new_graph is not None and rep.new_model is not None
    d = rep.to_dict()
    assert d["status"] == "relearned" and "new_graph_f1_after" in d["scores"]


def test_no_drift_on_control_stream(sim_model):
    rep = monitor(
        sim_model, DiscoveredGraph(tuple(VARIABLE_NAMES), [], "empty"), drift_stream(False)
    )
    assert rep.status == "stable" and not rep.scan.drift and rep.new_graph is None


def test_drift_detected_but_too_little_data_to_relearn(sim_model):
    rep = monitor(
        sim_model,
        DiscoveredGraph(tuple(VARIABLE_NAMES), [], "empty"),
        drift_stream(True, n=3600, switch=2520),
        min_relearn=1440,
    )
    assert rep.status == "drift_detected" and rep.new_graph is None


def test_detector_rejects_short_streams(sim_model):
    with pytest.raises(ValueError):
        DriftDetector().scan(sim_model, drift_stream(False, n=1800, switch=900))


def test_ensemble_with_bootstrap_graphs_reflects_structural_uncertainty(toy):
    # Two candidate graphs: one with x -> y, one without. A do(x) effect then varies
    # across members, so the interval is no longer degenerate.
    without = [e for e in TOY if e[:2] != ("x", "y")] + [("z", "y", 0)]
    graphs = [toy_graph(), toy_graph(without)]
    ens = ModelEnsemble.fit(toy, TOY, k=4, fraction=0.8, regressor="linear", seed=1, graphs=graphs)
    assert [("x", 1) in m.parents("y") for m in ens.members] == [True, False, True, False]
    model = StructuralModel.fit(toy, TOY, "linear", seed=1)
    ei = effect_interval(model, ens, toy, {"x": -2.0}, (700, 760), n_runs=10)
    assert min(ei.member_effects) < 0.05 < max(ei.member_effects)
    assert ei.upper - ei.lower > 0.1
    with pytest.raises(ValueError):
        ModelEnsemble.fit(toy, TOY, k=2, regressor="linear", graphs=[])


def test_stability_report_keeps_bootstrap_graphs(toy):
    rep = bootstrap_stability(toy, None, DiscoveryConfig(log_skewed=False), n_boot=2, seed=1)
    assert len(rep.graphs) == 2 and "graphs" not in rep.to_dict()


def test_change_point_at_the_reference_boundary(sim_model):
    """A shift right at the end of the reference period must still be located exactly."""
    stream = drift_stream(True, seed=11, n=4320, switch=1440)
    scan = DriftDetector().scan(sim_model, stream)
    assert scan.drift and abs(scan.change_point - 1440) <= 30
