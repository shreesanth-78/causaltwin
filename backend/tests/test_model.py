import numpy as np
import pandas as pd
import pytest

from causaltwin.discovery import DiscoveredGraph, Link, benchmark_frame
from causaltwin.discovery.fusion import fuse, stability_table
from causaltwin.ingest import CausalFrame
from causaltwin.model import (
    REGRESSORS,
    Intervention,
    StructuralModel,
    as_interventions,
    compare_case,
)
from causaltwin.model.evaluation import CaseResult
from causaltwin.simulator import EDGES, SELF_LAGS

TRUTH = list(EDGES) + [(v, v, 1) for v in SELF_LAGS]

# e -> x (0), z -> x (0), z -> y (0), x -> y (1), y -> o (0), x self-lag 1
TOY = [("e", "x", 0), ("z", "x", 0), ("z", "y", 0), ("x", "y", 1), ("y", "o", 0), ("x", "x", 1)]


def toy_frame(n: int = 2000, seed: int = 0) -> CausalFrame:
    rng = np.random.default_rng(seed)
    e = np.zeros(n)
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
    return CausalFrame(df, ("z", "x", "y"), ("e",), "o")


@pytest.fixture(scope="module")
def toy():
    return toy_frame()


@pytest.fixture(scope="module")
def linear_model(toy):
    return StructuralModel.fit(toy, TOY, "linear", seed=1)


# --- fitting -----------------------------------------------------------------------------


def test_fit_uses_given_parents_and_marks_exogenous(linear_model):
    m = linear_model
    assert set(m.parents("x")) == {("e", 0), ("z", 0), ("x", 1)}
    assert set(m.parents("y")) == {("z", 0), ("x", 1)}
    assert m.parents("o") == (("y", 0),)
    assert set(m.exogenous) == {"z", "e"}
    assert m.outcome == "o"
    assert m.order.index("x") < m.order.index("o") and m.order.index("y") < m.order.index("o")


def test_linear_fit_recovers_coefficients(linear_model):
    est = linear_model.nodes["y"].estimator
    coefs = dict(zip(linear_model.parents("y"), est.coef_, strict=True))
    assert coefs[("x", 1)] == pytest.approx(1.5, abs=0.05)
    assert coefs[("z", 0)] == pytest.approx(0.7, abs=0.05)
    assert linear_model.nodes["y"].score > 0.95
    assert linear_model.nodes["o"].score_name == "auc"


@pytest.mark.parametrize("regressor", REGRESSORS)
def test_every_regressor_fits_and_is_deterministic(toy, regressor):
    a = StructuralModel.fit(toy, TOY, regressor, seed=3)
    b = StructuralModel.fit(toy, TOY, regressor, seed=3)
    ra = a.rollout(toy, {"z": 1.0}, 500, 600, n_runs=4, seed=9)
    rb = b.rollout(toy, {"z": 1.0}, 500, 600, n_runs=4, seed=9)
    np.testing.assert_array_equal(ra.values, rb.values)
    assert a.summary()["regressor"] == regressor


def test_outcome_self_lag_and_event_targets_are_ignored(toy):
    links = TOY + [("o", "o", 1), ("x", "e", 0)]
    m = StructuralModel.fit(toy, links, "linear", seed=1)
    assert m.parents("o") == (("y", 0),)
    assert "e" not in m.nodes


@pytest.mark.parametrize("regressor", ["linear", "gbm_linear"])
def test_refinement_prunes_spurious_self_lag_and_keeps_true_one(toy, regressor):
    # y has no autoregression of its own (its persistence comes from x[t-1]); x does.
    m = StructuralModel.fit(toy, TOY + [("y", "y", 1)], regressor, seed=1)
    assert ("y", 1) not in m.parents("y")
    assert ("x", 1) in m.parents("x")
    assert [(lk.source, lk.target, lk.lag) for lk in m.pruned_links] == [("y", "y", 1)]
    kept = StructuralModel.fit(toy, TOY + [("y", "y", 1)], regressor, seed=1, refine_parents=False)
    assert ("y", 1) in kept.parents("y") and kept.pruned_links == []


def test_contemporaneous_cycle_is_broken_at_weakest_link(toy):
    graph = DiscoveredGraph(
        ("z", "x", "y", "e", "o"),
        [Link("x", "y", 0, support=0.9), Link("y", "x", 0, support=0.6), Link("y", "o", 0)],
        "t",
    )
    m = StructuralModel.fit(toy, graph, "linear", seed=1)
    assert [(lk.source, lk.target) for lk in m.dropped_links] == [("y", "x")]
    assert ("x", 0) in m.parents("y")


def test_fit_rejects_unknown_regressor(toy):
    with pytest.raises(ValueError):
        StructuralModel.fit(toy, TOY, "magic")


# --- do() rollout --------------------------------------------------------------------------


def test_do_forces_value_and_propagates_forward_through_lags(linear_model, toy):
    obs, intv = linear_model.do(toy, [Intervention("x", 5.0, 300, 350)], 250, 400, n_runs=6)
    x_obs, x_do = obs.series("x"), intv.series("x")
    y_obs, y_do = obs.series("y"), intv.series("y")
    assert np.all(x_do[:, 300:350] == 5.0)
    np.testing.assert_array_equal(x_do[:, :300], x_obs[:, :300])
    # x -> y has lag 1: y at t=300 is unchanged, y at t=301 sees x=5 at t=300.
    np.testing.assert_array_equal(y_do[:, 300], y_obs[:, 300])
    assert np.all(y_do[:, 301] > y_obs[:, 301])
    # Non-descendant z (exogenous) is untouched; outcome probability reacts.
    np.testing.assert_array_equal(intv.series("z"), obs.series("z"))
    assert intv.outage_probability((301, 350)) > obs.outage_probability((301, 350))
    # After the window x follows its equation again and decays back.
    assert abs(x_do[:, 380].mean() - x_obs[:, 380].mean()) < 0.5


def test_do_severs_incoming_edges(linear_model, toy):
    _, intv = linear_model.do(toy, {"x": 0.0}, 100, 400, n_runs=3)
    # Event windows (100-160, 400...) would normally move x; under do(x=0) nothing does.
    assert np.all(intv.series("x")[:, 100:400] == 0.0)


def test_intervention_before_rollout_shapes_history(linear_model, toy):
    _, intv = linear_model.do(toy, [Intervention("x", 9.0, 0, 201)], 200, 210, n_runs=2)
    assert intv.series("x")[0, 199] == 9.0


def test_noise_is_shared_between_observed_and_intervened(linear_model, toy):
    # Intervening on y (a sink apart from o) must not change x's noise draws.
    obs, intv = linear_model.do(toy, {"y": 0.0}, 200, 300, n_runs=5, seed=4)
    np.testing.assert_array_equal(obs.series("x"), intv.series("x"))


def test_outcome_is_a_probability(linear_model, toy):
    r = linear_model.rollout(toy, (), 100, 400, n_runs=3)
    p = r.series("o")[:, 100:400]
    assert p.min() >= 0 and p.max() <= 1


def test_rollout_validation(linear_model, toy):
    with pytest.raises(KeyError):
        linear_model.rollout(toy, {"nope": 1.0})
    with pytest.raises(ValueError):
        linear_model.rollout(toy.data.drop(columns=["y"]))
    with pytest.raises(ValueError):
        linear_model.rollout(toy, (), 300, 300)
    assert as_interventions({"x": 1}) == (Intervention("x", 1.0),)


# --- fusion --------------------------------------------------------------------------------


def g(links, method="pcmciplus"):
    return DiscoveredGraph(("a", "b", "c", "d"), links, method)


def test_fuse_support_majority_and_lag():
    g1 = g([Link("a", "b", 1), Link("b", "c", 0), Link("a", "a", 1)])
    g2 = g([Link("a", "b", 1), Link("c", "b", 0), Link("a", "d", 0)])
    g3 = g([Link("a", "b", 0), Link("c", "b", 0, "undirected"), Link("a", "a", 1)])
    fused = fuse([g1, g2, g3], min_support=0.6)
    by_pair = {lk.pair: lk for lk in fused.cross_links()}
    ab = by_pair[frozenset("ab")]
    assert (ab.source, ab.target, ab.lag, ab.support) == ("a", "b", 1, 1.0)
    bc = by_pair[frozenset("bc")]
    assert bc.kind == "undirected" and bc.support == 1.0  # 1 vs 1 vs undirected -> tie
    assert frozenset("ad") not in by_pair  # support 1/3
    assert any(lk.source == lk.target == "a" for lk in fused.links)
    assert fused.settings["n_graphs"] == 3


def test_fuse_validation_and_stability_order():
    with pytest.raises(ValueError):
        fuse([])
    with pytest.raises(ValueError):
        fuse([g([])], min_support=0)
    fused = fuse(
        [g([Link("a", "b", 1), Link("c", "d", 0)]), g([Link("a", "b", 1)])], min_support=0.5
    )
    table = stability_table(fused)
    assert [(r["source"], r["support"]) for r in table] == [("a", 1.0), ("c", 0.5)]


# --- ground-truth comparison ----------------------------------------------------------------


@pytest.fixture(scope="module")
def oracle_model():
    frame = benchmark_frame(42, n_steps=4320, n_events=12)
    return StructuralModel.fit(frame, TRUTH, "gbm_linear", seed=42)


def test_compare_case_reports_learned_and_true_effects(oracle_model):
    res = compare_case(oracle_model, "traffic_spike", {"traffic_spike": 0.0}, seed=42, n_runs=5)
    assert res.window == (330, 390)
    assert res.truth_p_observed > 0.5 and res.truth_p_do == 0.0
    assert res.learned_effect > 0.3
    assert res.direction_correct
    d = res.to_dict()
    assert {"abs_error_do", "abs_error_effect", "direction_correct"} <= set(d)


def test_case_result_arithmetic():
    r = CaseResult("s", {"x": 0}, (0, 10), 0.5, 0.1, 0.4, 0.3, 12.0)
    assert r.truth_effect == pytest.approx(0.4)
    assert r.learned_effect == pytest.approx(0.1)
    assert r.abs_error_do == pytest.approx(0.2)
    assert r.abs_error_effect == pytest.approx(0.3)
    assert r.direction_correct
    assert not CaseResult("s", {}, (0, 1), 0.5, 0.1, 0.4, 0.4, 0).direction_correct
