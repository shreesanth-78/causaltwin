"""API routes: scenarios, ground truth, discovery, fusion, model fitting and what-if."""

from __future__ import annotations

import numpy as np
from fastapi import APIRouter, HTTPException

from causaltwin.api import schemas, store
from causaltwin.config import get_settings
from causaltwin.discovery import DiscoveryConfig, benchmark_frame, discover, evaluate_graph
from causaltwin.discovery.fusion import fuse, stability_table
from causaltwin.ingest import from_simulation
from causaltwin.model import Intervention, StructuralModel
from causaltwin.simulator import (
    CONFOUNDERS,
    EDGES,
    OUTCOME,
    SCENARIOS,
    SELF_LAGS,
    VARIABLES,
    get_scenario,
    simulate,
)
from causaltwin.simulator import Intervention as SimIntervention

router = APIRouter(prefix="/api")


def _seed(seed: int | None) -> int:
    return get_settings().random_seed if seed is None else seed


def _discovery(id_: str) -> store.DiscoveryRecord:
    rec = store.discoveries.get(id_)
    if rec is None:
        raise HTTPException(404, f"Unknown discovery id {id_!r}")
    return rec


def _model(id_: str) -> store.ModelRecord:
    rec = store.models.get(id_)
    if rec is None:
        raise HTTPException(404, f"Unknown model id {id_!r}")
    return rec


def _graph_out(graph) -> schemas.GraphOut:
    return schemas.GraphOut(**graph.to_dict())


def _discovery_out(rec: store.DiscoveryRecord) -> schemas.DiscoveryOut:
    return schemas.DiscoveryOut(
        id=rec.id,
        seed=rec.seed,
        n_steps=rec.n_steps,
        graph=_graph_out(rec.graph),
        evaluation=rec.evaluation.to_dict(),
    )


# --- simulator / ground truth ----------------------------------------------------------


@router.get("/scenarios", response_model=list[schemas.ScenarioOut])
def list_scenarios() -> list[schemas.ScenarioOut]:
    return [
        schemas.ScenarioOut(
            name=sc.name,
            description=sc.description,
            n_steps=sc.n_steps,
            incident_window=sc.incident_window,
            events=[schemas.EventOut(**e.to_dict()) for e in sc.events],
        )
        for sc in SCENARIOS.values()
    ]


@router.get("/graph/truth", response_model=schemas.TruthGraphOut)
def truth_graph() -> schemas.TruthGraphOut:
    return schemas.TruthGraphOut(
        variables=[
            {"name": v.name, "kind": v.kind, "unit": v.unit, "description": v.description}
            for v in VARIABLES
        ],
        edges=[schemas.EdgeOut(source=p, target=c, lag=lag) for p, c, lag in EDGES],
        self_lags=list(SELF_LAGS),
        confounders=list(CONFOUNDERS),
        outcome=OUTCOME,
    )


# --- discovery -------------------------------------------------------------------------


@router.post("/discovery", response_model=schemas.DiscoveryOut)
def run_discovery(req: schemas.DiscoveryRequest) -> schemas.DiscoveryOut:
    seed = _seed(req.seed)
    payload = req.model_dump() | {"seed": seed}
    id_ = store.make_id("disc", payload)
    cached = store.discoveries.get(id_)
    if cached is not None:
        return _discovery_out(cached)
    config = DiscoveryConfig(
        method=req.method,
        tau_max=req.tau_max,
        alpha=req.alpha,
        window=req.window,
        step=req.step,
        min_support=req.min_support,
        log_skewed=req.log_skewed,
        event_regimes=req.event_regimes,
    )
    frame = benchmark_frame(seed, req.n_steps, req.n_events)
    graph = discover(frame, config)
    rec = store.DiscoveryRecord(
        id_, seed, req.n_steps, req.n_events, frame, graph, evaluate_graph(graph)
    )
    store.discoveries.put(id_, rec)
    return _discovery_out(rec)


@router.get("/discovery/{discovery_id}", response_model=schemas.DiscoveryOut)
def get_discovery(discovery_id: str) -> schemas.DiscoveryOut:
    return _discovery_out(_discovery(discovery_id))


@router.get("/discovery/{discovery_id}/stability", response_model=schemas.StabilityOut)
def get_stability(discovery_id: str) -> schemas.StabilityOut:
    rec = _discovery(discovery_id)
    return schemas.StabilityOut(
        id=rec.id, links=[schemas.LinkOut(**r) for r in stability_table(rec.graph)]
    )


@router.post("/graph/fuse", response_model=schemas.FuseOut)
def fuse_graphs(req: schemas.FuseRequest) -> schemas.FuseOut:
    recs = [_discovery(i) for i in req.ids]
    fused = fuse([r.graph for r in recs], req.min_support)
    id_ = store.make_id("fused", {"ids": req.ids, "min_support": req.min_support})
    base = recs[0]
    evaluation = evaluate_graph(fused)
    store.discoveries.put(
        id_,
        store.DiscoveryRecord(
            id_, base.seed, base.n_steps, base.n_events, base.frame, fused, evaluation
        ),
    )
    return schemas.FuseOut(
        id=id_,
        sources=req.ids,
        graph=_graph_out(fused),
        evaluation=evaluation.to_dict(),
        stability=[schemas.LinkOut(**r) for r in stability_table(fused)],
    )


# --- structural model ------------------------------------------------------------------


@router.post("/model", response_model=schemas.ModelOut)
def fit_model(req: schemas.ModelRequest) -> schemas.ModelOut:
    disc = _discovery(req.discovery_id)
    id_ = store.make_id("model", req.model_dump())
    cached = store.models.get(id_)
    if cached is None:
        if req.train_steps is not None:
            events = req.train_events or max(
                1, round(disc.n_events * req.train_steps / disc.n_steps)
            )
            frame = benchmark_frame(disc.seed, req.train_steps, events)
        elif disc.frame is not None:
            frame = disc.frame
        else:
            frame = benchmark_frame(disc.seed, disc.n_steps, disc.n_events)
        model = StructuralModel.fit(frame, disc.graph, req.regressor, seed=disc.seed)
        cached = store.ModelRecord(id_, disc.id, model, train_frame=frame)
        store.models.put(id_, cached)
    return schemas.ModelOut(
        id=cached.id, discovery_id=cached.discovery_id, summary=cached.model.summary()
    )


@router.get("/model/{model_id}", response_model=schemas.ModelOut)
def get_model(model_id: str) -> schemas.ModelOut:
    rec = _model(model_id)
    return schemas.ModelOut(id=rec.id, discovery_id=rec.discovery_id, summary=rec.model.summary())


# --- what-if ---------------------------------------------------------------------------


def _round(xs: np.ndarray) -> list[float]:
    return [round(float(x), 6) for x in xs]


@router.post("/whatif", response_model=schemas.WhatIfOut)
def what_if(req: schemas.WhatIfRequest) -> schemas.WhatIfOut:
    rec = _model(req.model_id)
    model = rec.model
    try:
        sc = get_scenario(req.scenario)
    except KeyError as exc:
        raise HTTPException(422, str(exc)) from None
    unknown = [iv.variable for iv in req.interventions if iv.variable not in model.variables]
    if unknown:
        raise HTTPException(422, f"Unknown variable(s): {unknown}")
    bad = [v for v in req.trajectories if v not in model.variables]
    if bad:
        raise HTTPException(422, f"Unknown trajectory variable(s): {bad}")
    if model.outcome is None:
        raise HTTPException(422, "Model has no outcome variable")

    seed = _seed(req.seed)
    window = req.window or sc.incident_window or (0, sc.n_steps)
    if not 0 <= window[0] < window[1] <= sc.n_steps:
        raise HTTPException(422, f"Window must lie within [0, {sc.n_steps}]")
    start = max(model.max_lag, window[0] - req.warmup)

    truth_obs = simulate(sc, seed, req.n_runs)
    context = from_simulation(truth_obs, run=0)
    ivs = [Intervention(i.variable, i.value, i.start, i.end) for i in req.interventions]
    obs, intv = model.do(context, ivs, start, window[1], req.n_runs, seed)

    learned = schemas.ProbabilityOut(
        observed=obs.outage_probability(window),
        intervened=intv.outage_probability(window),
        effect=obs.outage_probability(window) - intv.outage_probability(window),
    )
    trajectories: dict[str, dict[str, list[float]]] = {
        v: {
            "learned_observed": _round(obs.mean_trajectory(v, window)),
            "learned_intervened": _round(intv.mean_trajectory(v, window)),
        }
        for v in req.trajectories
    }

    truth = None
    if req.compare_truth:
        sim_ivs = [SimIntervention(i.variable, i.value, i.start, i.end) for i in req.interventions]
        truth_do = simulate(sc, seed, req.n_runs, sim_ivs)
        p_obs, p_do = truth_obs.outage_probability(window), truth_do.outage_probability(window)
        truth = schemas.ProbabilityOut(observed=p_obs, intervened=p_do, effect=p_obs - p_do)
        for v in req.trajectories:
            a, b = window
            trajectories[v]["truth_observed"] = _round(truth_obs.data[v][:, a:b].mean(axis=0))
            trajectories[v]["truth_intervened"] = _round(truth_do.data[v][:, a:b].mean(axis=0))

    interval = None
    if req.uncertainty:
        from causaltwin.confidence import ModelEnsemble, effect_interval
        from causaltwin.confidence.intervals import Z

        if req.level not in Z:
            raise HTTPException(422, f"level must be one of {sorted(Z)}")
        if req.ensemble_size not in rec.ensembles:
            if rec.train_frame is None:
                raise HTTPException(422, "Model has no training data for an ensemble")
            disc = _discovery(rec.discovery_id)
            rec.ensembles[req.ensemble_size] = ModelEnsemble.fit(
                rec.train_frame,
                disc.graph,
                k=req.ensemble_size,
                regressor=model.regressor,
                seed=model.seed,
            )
        interval = effect_interval(
            model,
            rec.ensembles[req.ensemble_size],
            context,
            ivs,
            window,
            start=start,
            n_runs=req.n_runs,
            seed=seed,
            level=req.level,
        ).to_dict()

    return schemas.WhatIfOut(
        model_id=rec.id,
        scenario=sc.name,
        window=(int(window[0]), int(window[1])),
        rollout=(int(start), int(window[1])),
        n_runs=req.n_runs,
        seed=seed,
        learned=learned,
        truth=truth,
        trajectories=trajectories,
        interval=interval,
    )


# --- confidence layer --------------------------------------------------------------------


def _discovery_frame(rec: store.DiscoveryRecord):
    return (
        rec.frame if rec.frame is not None else benchmark_frame(rec.seed, rec.n_steps, rec.n_events)
    )


@router.post("/discovery/{discovery_id}/bootstrap", response_model=schemas.BootstrapOut)
def bootstrap(discovery_id: str, req: schemas.BootstrapRequest) -> schemas.BootstrapOut:
    from causaltwin.confidence import bootstrap_stability

    rec = _discovery(discovery_id)
    key = (req.n_boot, req.fraction)
    if key not in rec.stability:
        config = DiscoveryConfig(
            **{
                k: v
                for k, v in rec.graph.settings.items()
                if k in ("method", "tau_max", "alpha", "ci_test", "min_support", "log_skewed")
            }
        )
        rec.stability[key] = bootstrap_stability(
            _discovery_frame(rec), rec.graph, config, req.n_boot, req.fraction, seed=rec.seed
        )
    report = rec.stability[key]
    return schemas.BootstrapOut(
        id=rec.id, report=report.to_dict(), calibration=report.calibration(EDGES)
    )


@router.post("/discovery/{discovery_id}/refute", response_model=schemas.RefuteOut)
def refute(discovery_id: str, req: schemas.RefuteRequest) -> schemas.RefuteOut:
    from causaltwin.confidence import refute_edge, refute_graph
    from causaltwin.confidence.refute import GraphRefutation

    rec = _discovery(discovery_id)
    frame = _discovery_frame(rec)
    if req.edges is None:
        result = refute_graph(frame, rec.graph, seed=rec.seed, num_simulations=req.num_simulations)
    else:
        unknown = sorted({v for e in req.edges for v in (e.source, e.target)} - set(frame.columns))
        if unknown:
            raise HTTPException(422, f"Unknown variable(s): {unknown}")
        result = GraphRefutation(
            tuple(
                refute_edge(
                    frame, rec.graph, e.source, e.target, e.lag, rec.seed, req.num_simulations
                )
                for e in req.edges
            )
        )
    return schemas.RefuteOut(
        id=rec.id, counts=result.counts(), edges=[e.to_dict() for e in result.edges]
    )


@router.post("/drift", response_model=schemas.DriftOut)
def drift(req: schemas.DriftRequest) -> schemas.DriftOut:
    from causaltwin.confidence import monitor
    from causaltwin.simulator import REGIME_SHIFTS, random_scenario, truth_edges

    rec = _model(req.model_id)
    disc = _discovery(rec.discovery_id)
    if req.shift is not None and req.shift not in REGIME_SHIFTS:
        raise HTTPException(422, f"Unknown shift {req.shift!r}; available: {sorted(REGIME_SHIFTS)}")
    seed = _seed(req.seed)
    switch_at = req.switch_at if req.switch_at is not None else req.n_steps // 2
    if switch_at >= req.n_steps:
        raise HTTPException(422, "switch_at must lie inside the stream")
    scenario = random_scenario(seed, req.n_steps, req.n_events) if req.n_events else None
    if scenario is None:
        from causaltwin.simulator import Scenario

        scenario = Scenario("quiet", (), req.n_steps)
    regimes = [(switch_at, REGIME_SHIFTS[req.shift])] if req.shift else []
    stream = from_simulation(simulate(scenario, seed, regimes=regimes))
    after = truth_edges(REGIME_SHIFTS[req.shift]) if req.shift else truth_edges()
    try:
        report = monitor(
            rec.model,
            disc.graph,
            stream,
            min_relearn=req.min_relearn,
            regressor=rec.model.regressor,
            truth_before=EDGES,
            truth_after=after,
            true_change_point=switch_at if req.shift else None,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return schemas.DriftOut(
        model_id=rec.id,
        shift=req.shift,
        switch_at=switch_at if req.shift else None,
        report=report.to_dict(),
    )


# --- recommendations -------------------------------------------------------------------


@router.post("/recommend", response_model=schemas.RecommendOut)
def recommend_fix(req: schemas.RecommendRequest) -> schemas.RecommendOut:
    from causaltwin.baseline import NaiveBaseline
    from causaltwin.recommend import judge, make_incident, recommend

    rec = _model(req.model_id)
    try:
        if req.incident_seed is not None:
            incident = make_incident(req.scenario, req.incident_seed)
        else:
            incident = get_scenario(req.scenario)
    except (KeyError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from None
    if incident.incident_window is None:
        raise HTTPException(422, f"Scenario {req.scenario!r} has no incident window")
    if rec.model.outcome is None:
        raise HTTPException(422, "Model has no outcome variable")

    seed = _seed(req.seed)
    window = incident.incident_window
    t_d = window[0] + req.detection_delay
    if t_d >= window[1]:
        raise HTTPException(422, "detection_delay must leave part of the incident window")
    # The "observed world" is run 0 of the incident; recommenders only see it up to t_d.
    context = from_simulation(simulate(incident, seed, 1), run=0)
    causal = recommend(
        rec.model, context, window, req.target, n_runs=req.n_runs, seed=seed, decision_time=t_d
    )
    recs = [causal]

    naive = None
    if req.compare_naive:
        if rec.baseline is None:
            if rec.train_frame is None:
                raise HTTPException(422, "Model has no training data for the naive baseline")
            rec.baseline = NaiveBaseline.fit(rec.train_frame, seed=rec.model.seed)
        naive = rec.baseline.recommend(context, window, req.target, decision_time=t_d)
        recs.append(naive)

    verdicts = None
    if req.judge:
        # Evaluation only, after both recommendations are fixed: consult the true simulator.
        before = simulate(incident, seed, req.judge_runs).outage_probability((t_d, window[1]))
        verdicts = [
            judge(r, incident, req.scenario, seed, before, req.judge_runs, req.target).to_dict()
            for r in recs
        ]

    return schemas.RecommendOut(
        model_id=rec.id,
        scenario=req.scenario,
        incident=incident.name,
        window=(int(window[0]), int(window[1])),
        decision_time=t_d,
        causal=causal.to_dict(),
        naive=naive.to_dict() if naive else None,
        verdicts=verdicts,
    )
