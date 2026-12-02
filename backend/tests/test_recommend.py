import numpy as np
import pandas as pd
import pytest

from causaltwin.baseline import NaiveBaseline
from causaltwin.discovery import benchmark_frame
from causaltwin.ingest import CausalFrame, from_simulation
from causaltwin.model import StructuralModel
from causaltwin.recommend import (
    DEFAULT_LEVERS,
    DETECTION_DELAY,
    ROOT_CAUSES,
    Lever,
    Recommendation,
    Verdict,
    classify,
    decision_point,
    judge,
    known_at,
    make_incident,
    recommend,
    run_court,
    summarise,
)
from causaltwin.simulator import EDGES, SELF_LAGS, get_scenario, simulate

TRUTH = list(EDGES) + [(v, v, 1) for v in SELF_LAGS]


# --- levers ------------------------------------------------------------------------------


def test_lever_grid_magnitude_and_cost():
    lv = Lever("cpu_util", "continuous", "scale out", 1.5, 30.0, 70.0)
    assert lv.grid(5) == [30.0, 40.0, 50.0, 60.0, 70.0]
    assert lv.magnitude(50.0, 90.0) == pytest.approx(1.0)
    assert lv.cost(50.0, 90.0) == pytest.approx(3.0)
    assert lv.clip(100.0) == 70.0
    ev = Lever("deploy", "event", "roll back", 1.0)
    assert ev.grid() == [0.0] and ev.magnitude(0.0, 0.8) == pytest.approx(0.8)
    assert ev.describe(0.0) == "roll back" and lv.describe(50.0) == "scale out to 50"
    with pytest.raises(ValueError):
        Lever("x", "continuous", "a", 1.0, 5.0, 5.0)
    with pytest.raises(ValueError):
        Lever("x", "event", "a", 0.0)


def test_default_levers_exclude_symptoms():
    names = {lv.variable for lv in DEFAULT_LEVERS}
    assert {"deploy", "config_push", "traffic_spike", "cpu_util", "db_connections"} <= names
    assert not names & {"api_latency_ms", "error_rate", "db_latency_ms", "outage"}
    assert ROOT_CAUSES["compound"] == {"traffic_spike", "config_push"}


# --- optimizer on a toy SCM -----------------------------------------------------------------

# e -> x (0), z -> x (0), z -> y (0), x -> y (1), y -> o (0), x self-lag
TOY = [("e", "x", 0), ("z", "x", 0), ("z", "y", 0), ("x", "y", 1), ("y", "o", 0), ("x", "x", 1)]
TOY_LEVERS = (
    Lever("e", "event", "remove event", 3.0),
    Lever("x", "continuous", "cap x", 1.0, -2.0, 2.0),
)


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
    return CausalFrame(
        pd.DataFrame({"z": z, "x": x, "y": y, "e": e, "o": o}), ("z", "x", "y"), ("e",), "o"
    )


@pytest.fixture(scope="module")
def toy():
    frame = toy_frame()
    return frame, StructuralModel.fit(frame, TOY, "linear", seed=1)


def test_optimizer_finds_cheapest_passing_intervention(toy):
    frame, model = toy
    rec = recommend(model, frame, (700, 760), target=0.05, levers=TOY_LEVERS, n_runs=10, seed=3)
    assert rec.risk_before > 0.2
    assert rec.meets_target and rec.best.risk <= 0.05
    # x is the cheaper lever; refinement finds a setting gentler than the grid's extreme.
    assert rec.best.variables == ("x",)
    assert -2.0 < rec.best.settings[0][1] < 2.0
    passing = [c for c in rec.alternatives if c.risk <= 0.05]
    assert all(c.cost >= rec.best.cost for c in passing)
    assert any(c.variables == ("e",) and c.risk <= 0.05 for c in rec.alternatives)
    d = rec.to_dict()
    assert d["recommendation"]["settings"][0]["variable"] == "x"
    assert d["details"]["n_candidates"] == len(rec.alternatives) + 1


def test_optimizer_is_deterministic(toy):
    frame, model = toy
    a = recommend(model, frame, (700, 760), levers=TOY_LEVERS, n_runs=5, seed=3)
    b = recommend(model, frame, (700, 760), levers=TOY_LEVERS, n_runs=5, seed=3)
    assert a.to_dict() == b.to_dict()


def test_optimizer_falls_back_when_target_unreachable(toy):
    frame, model = toy
    weak = (Lever("x", "continuous", "nudge x", 1.0, 1.5, 2.0), Lever("e", "event", "rm", 3.0))
    rec = recommend(model, frame, (700, 760), target=1e-6, levers=weak, n_runs=5, seed=3)
    assert not rec.meets_target
    assert rec.details["combination_tried"]
    assert rec.best.risk == min(c.risk for c in (rec.best, *rec.alternatives))


def test_batched_rollout_matches_single_rollouts(toy):
    frame, model = toy
    specs = [{}, {"x": 0.0}, {"e": 0.0}]
    batch = model.rollout_many(frame, specs, 600, 700, n_runs=4, seed=2)
    for spec, res in zip(specs, batch, strict=True):
        single = model.rollout(frame, spec, 600, 700, n_runs=4, seed=2)
        np.testing.assert_array_equal(res.values, single.values)


# --- naive baseline ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def train():
    return benchmark_frame(42, n_steps=4320, n_events=12)


@pytest.fixture(scope="module")
def baseline(train):
    return NaiveBaseline.fit(train, seed=42)


def test_baseline_ranks_features_and_picks_actionable_lever(baseline):
    incident = get_scenario("traffic_spike")
    context = from_simulation(simulate(incident, 42))
    rec = baseline.recommend(context, incident.incident_window)
    ranking = rec.details["shap_ranking"]
    assert len(ranking) == len(baseline.features)
    assert [r["mean_abs_shap"] for r in ranking] == sorted(
        (r["mean_abs_shap"] for r in ranking), reverse=True
    )
    lever = rec.details["chosen_lever"]
    assert lever in {lv.variable for lv in DEFAULT_LEVERS}
    assert set(rec.details["skipped_non_actionable"]).isdisjoint(
        {lv.variable for lv in DEFAULT_LEVERS}
    )
    assert rec.method == "naive" and rec.best.variables == (lever,)


def test_baseline_is_deterministic(train):
    a, b = NaiveBaseline.fit(train, seed=1), NaiveBaseline.fit(train, seed=1)
    df = train.data.iloc[:500]
    np.testing.assert_array_equal(a.predict_proba(df), b.predict_proba(df))


def test_baseline_needs_outcome_variation():
    df = pd.DataFrame({"a": np.arange(10.0), "o": np.zeros(10)})
    with pytest.raises(ValueError):
        NaiveBaseline.fit(CausalFrame(df, ("a",), (), "o"))


# --- Intervention Court ------------------------------------------------------------------------


def test_make_incident_jitters_reproducibly():
    a, b = make_incident("bad_deploy", 5), make_incident("bad_deploy", 5)
    assert a == b and a != make_incident("bad_deploy", 6)
    template = get_scenario("bad_deploy")
    shift = a.events[0].start - template.events[0].start
    assert abs(shift) <= 60
    assert a.incident_window == tuple(w + shift for w in template.incident_window)
    assert 0.8 * template.events[0].magnitude <= a.events[0].magnitude <= 1.0
    comp = make_incident("compound", 3)
    t = get_scenario("compound")
    assert comp.events[1].start - comp.events[0].start == t.events[1].start - t.events[0].start
    with pytest.raises(ValueError):
        make_incident("baseline", 1)


def test_classify_verdicts():
    assert classify(0.5, 0.01) == "prevented"
    assert classify(0.5, 0.2) == "mitigated"
    assert classify(0.5, 0.35) == "ineffective"
    assert classify(0.5, 0.49) == "trap"
    assert classify(0.3, 0.4) == "trap"
    assert classify(0.04, 0.04) == "no_incident"


def test_judge_uses_true_simulator():
    incident = make_incident("config_push", 42)
    window = incident.incident_window
    obs = simulate(incident, 42, 5)
    before = obs.outage_probability(window)
    from causaltwin.recommend import Candidate

    fix = Candidate((("config_push", 0.0),), ("revert",), 1.0, 2.0, 0.0)
    trap = Candidate((("cpu_util", 45.0),), ("scale",), 1.0, 2.0, 0.0)
    v_fix = judge(
        Recommendation("causal", window, 0.05, 0.6, fix, True),
        incident,
        "config_push",
        42,
        before,
        5,
    )
    v_trap = judge(
        Recommendation("naive", window, 0.05, 0.6, trap, True),
        incident,
        "config_push",
        42,
        before,
        5,
    )
    assert v_fix.verdict == "prevented" and v_fix.root_cause
    assert v_trap.verdict == "trap" and not v_trap.root_cause
    assert v_fix.to_dict()["true_reduction"] == pytest.approx(before, abs=1e-4)


def test_summarise_rates():
    def v(verdict, root, reduction):
        return Verdict(
            "m",
            "i",
            "s",
            0,
            ("x",),
            (("x", 1.0),),
            2.0,
            0.5,
            0.0,
            0.5,
            0.5 - reduction,
            verdict,
            root,
        )

    s = summarise(
        "m",
        [
            v("prevented", True, 0.5),
            v("trap", False, 0.0),
            v("mitigated", False, 0.3),
            v("trap", False, -0.1),
            v("no_incident", True, 0.0),  # excluded from every rate
        ],
    )
    assert (s.n, s.n_no_incident) == (4, 1)
    assert (s.prevention_rate, s.mitigation_rate, s.trap_rate, s.root_cause_rate) == (
        0.25,
        0.5,
        0.5,
        0.25,
    )
    assert s.mean_true_reduction == pytest.approx(0.175)
    assert s.lever_counts == {"x": 4}
    assert summarise("m", []).n == 0


@pytest.fixture(scope="module")
def oracle_linear(train):
    return StructuralModel.fit(train, TRUTH, "linear", seed=42)


def test_multi_seed_court_causal_beats_naive_on_config_push(oracle_linear, baseline):
    model = oracle_linear
    report = run_court(
        model,
        baseline,
        scenarios=["config_push"],
        n_seeds=2,
        base_seed=42,
        n_runs_model=5,
        n_runs_judge=5,
    )
    assert report.seeds == (42, 43)
    assert len(report.verdicts) == 4  # 2 incidents x 2 methods
    summary = report.summary()
    # The cheapest sufficient fix need not be the root cause (here a small DB-pool change can
    # undercut reverting the config); what matters is that it truly works.
    assert summary["causal"].prevention_rate == 1.0
    assert summary["causal"].trap_rate == 0.0
    assert summary["causal"].mean_true_reduction >= summary["naive"].mean_true_reduction
    assert summary["causal"].mean_cost <= summary["naive"].mean_cost
    d = report.to_dict()
    assert set(d["by_scenario"]) == {"config_push"} and len(d["verdicts"]) == 4
    assert (d["total_incidents"], d["evaluated_incidents"], d["no_incident_count"]) == (2, 2, 0)
    assert d["by_scenario"]["config_push"]["total_incidents"] == 2
    assert set(d["by_scenario"]["config_push"]["methods"]) == {"causal", "naive"}


# --- isolation: decisions use only telemetry observed before the decision time ------------


def scrambled_after(frame, t_d: int, seed: int = 0) -> pd.DataFrame:
    """Same telemetry before ``t_d``, random garbage from ``t_d`` on."""
    df = frame.data.copy()
    rng = np.random.default_rng(seed)
    df.iloc[t_d:] = rng.uniform(0, 100, size=df.iloc[t_d:].shape)
    return df


def test_known_at_hides_the_future(toy):
    frame, _ = toy
    known = known_at(frame, 700)
    pd.testing.assert_frame_equal(known.iloc[:700], frame.data.iloc[:700])
    assert (known.iloc[700:] == frame.data.iloc[699]).all().all()
    with pytest.raises(ValueError):
        known_at(frame, 0)
    assert decision_point((600, 780)) == 600 + DETECTION_DELAY
    with pytest.raises(ValueError):
        decision_point((600, 780), 600)
    with pytest.raises(ValueError):
        decision_point((600, 780), 780)


def test_causal_recommendation_ignores_post_decision_telemetry(toy):
    frame, model = toy
    window, t_d = (700, 760), 705
    a = recommend(model, frame, window, levers=TOY_LEVERS, n_runs=5, seed=3, decision_time=t_d)
    b = recommend(
        model,
        scrambled_after(frame, t_d),
        window,
        levers=TOY_LEVERS,
        n_runs=5,
        seed=3,
        decision_time=t_d,
    )
    assert a.to_dict() == b.to_dict()
    assert a.window == (t_d, 760) and a.details["decision_time"] == t_d


def test_naive_recommendation_ignores_post_decision_telemetry(baseline):
    incident = make_incident("config_push", 42)
    window = incident.incident_window
    t_d = window[0] + DETECTION_DELAY
    context = from_simulation(simulate(incident, 42))
    a = baseline.recommend(context, window, decision_time=t_d)
    b = baseline.recommend(scrambled_after(context, t_d), window, decision_time=t_d)
    assert a.to_dict() == b.to_dict()
    assert a.window == (t_d, window[1])


def test_court_does_not_depend_on_worker_count(oracle_linear, baseline):
    kwargs = dict(
        scenarios=["traffic_spike"], n_seeds=2, base_seed=7, n_runs_model=4, n_runs_judge=4
    )
    serial = run_court(oracle_linear, baseline, workers=1, **kwargs)
    parallel = run_court(oracle_linear, baseline, workers=2, **kwargs)
    assert serial.to_dict() == parallel.to_dict()


def test_report_counts_no_incident_once_per_incident():
    def v(method, incident, verdict):
        return Verdict(method, incident, "s", 0, (), (), 0.0, 0, 0, 0.01, 0.01, verdict, False)

    from causaltwin.recommend import CourtReport

    report = CourtReport(
        (0,),
        ("s",),
        0.05,
        (
            v("causal", "a", "no_incident"),
            v("naive", "a", "no_incident"),
            v("causal", "b", "prevented"),
            v("naive", "b", "trap"),
        ),
    )
    c = report.counts()
    assert (c.total_incidents, c.evaluated_incidents, c.no_incident_count) == (2, 1, 1)
    assert report.summary()["causal"].n == 1 and report.summary()["causal"].n_no_incident == 1
