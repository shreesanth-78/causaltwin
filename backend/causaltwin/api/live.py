"""Live twin sessions: step/stream telemetry, inject incidents and regime shifts, re-learn,
and run what-ifs and recommendations against the running cluster (methodology section 6).
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from causaltwin.api.learned import ensemble_for, learned_for
from causaltwin.api.reports import benchmark_edge_confidence, benchmark_scoreboard
from causaltwin.api.store import BoundedStore
from causaltwin.config import get_settings
from causaltwin.discovery import DiscoveredGraph, discover, evaluate_graph
from causaltwin.explain.facts import NarrativeFacts
from causaltwin.ingest import CausalFrame
from causaltwin.model import Intervention, StructuralModel
from causaltwin.simulator import (
    DEFAULT_PARAMS,
    DOMAINS,
    EVENT_VARIABLES,
    OUTCOME,
    REGIME_SHIFTS,
    VARIABLE_NAMES,
    Event,
    truth_edges,
)
from causaltwin.simulator import Intervention as SimIntervention
from causaltwin.simulator.stream import StreamingSimulator, outage_probability_forks

STABILITY_HIGH, STABILITY_MEDIUM = 0.8, 0.5  # same tiers as confidence.stability

router = APIRouter(prefix="/api")

PREROLL = 1440
BACKGROUND_DURATIONS = {"deploy": (60, 150), "config_push": (30, 90), "traffic_spike": (20, 60)}
METRICS = tuple(v for v in VARIABLE_NAMES if v not in EVENT_VARIABLES and v != OUTCOME)


# --- session ------------------------------------------------------------------------------


def retain_unobserved(
    old: DiscoveredGraph, new: DiscoveredGraph
) -> tuple[DiscoveredGraph, set[tuple[str, str]]]:
    """Keep ``old`` edges that touch a variable which never varied in the re-learning data.

    Discovery drops constant columns (e.g. an event that never fired, or no outages), so it
    has no evidence about their edges either way. Those edges are carried over and reported
    as ``retained`` instead of being shown as removed.
    """
    unobserved = set(new.dropped)
    if not unobserved:
        return new, set()
    keep = [
        lk
        for lk in old.links
        if lk.source != lk.target and (lk.source in unobserved or lk.target in unobserved)
    ]
    merged = DiscoveredGraph(
        variables=new.variables,
        links=list(new.links) + keep,
        method=new.method,
        settings=new.settings | {"retained_unobserved": sorted(unobserved)},
        dropped=new.dropped,
        n_windows=new.n_windows,
    )
    return merged, {(lk.source, lk.target) for lk in keep}


def _edge_rows(graph: DiscoveredGraph) -> dict[tuple[str, str], dict[str, Any]]:
    edges: dict[tuple[str, str], dict[str, Any]] = {}
    for lk in graph.cross_links():
        key = (lk.source, lk.target)
        row = edges.setdefault(
            key,
            {
                "source": lk.source,
                "target": lk.target,
                "lags": [],
                "support": 0.0,
                "kind": lk.kind,
            },
        )
        row["lags"] = sorted({*row["lags"], lk.lag})
        row["support"] = round(max(row["support"], float(lk.support)), 4)
    return edges


@dataclass
class Session:
    id: str
    seed: int
    fast: bool
    sim: StreamingSimulator
    graph: DiscoveredGraph
    model: StructuralModel
    train_frame: CausalFrame
    discovery_frame: CausalFrame | None = None
    rows: list[dict[str, float]] = field(default_factory=list)
    graph_version: int = 1
    previous_graph: DiscoveredGraph | None = None
    relearn_from: int = 0
    last_drift: dict[str, Any] | None = None
    baseline: object | None = None
    ensembles: dict[int, object] = field(default_factory=dict)
    retained: set[tuple[str, str]] = field(default_factory=set)
    background_rate: float = 0.0  # random incidents per simulated day
    background_rng: np.random.Generator | None = field(default=None, repr=False)
    refutations: dict[tuple[int, str, str], dict[str, Any]] = field(default_factory=dict)
    court: list[dict[str, Any]] = field(default_factory=list)
    initial_score: dict[str, Any] | None = None
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def now(self) -> int:
        return self.sim.t

    def _maybe_background_incident(self) -> None:
        if self.background_rate <= 0:
            return
        if self.background_rng is None:
            self.background_rng = np.random.default_rng(self.seed + 7919)
        rng = self.background_rng
        if rng.random() >= self.background_rate / 1440:
            return
        kind = str(rng.choice(EVENT_VARIABLES))
        if any(e.kind == kind for e in self.sim.active_events()):
            return
        lo, hi = BACKGROUND_DURATIONS[kind]
        duration = int(rng.integers(lo, hi + 1))
        magnitude = round(float(rng.uniform(0.4, 0.9)), 2)
        t = self.sim.t
        self.sim.add_event(Event(kind, t, t + duration, magnitude, "background"))

    def step(self, n: int) -> list[dict[str, float]]:
        new = []
        for _ in range(n):
            self._maybe_background_incident()
            row = self.sim.step()
            new.append({k: round(v, 5) for k, v in row.items()})
        self.rows.extend(new)
        return new

    def history(self, start: int = 0) -> pd.DataFrame:
        df = pd.DataFrame(self.rows[start:]).set_index("minute")
        return df[list(VARIABLE_NAMES)]

    def frame(self, start: int = 0) -> CausalFrame:
        return CausalFrame(self.history(start), METRICS, tuple(EVENT_VARIABLES), OUTCOME)

    def context(self, horizon: int) -> pd.DataFrame:
        """History up to now, extended ``horizon`` rows by persistence (no look-ahead)."""
        df = self.history().reset_index(drop=True)
        pad = pd.DataFrame([df.iloc[-1].to_numpy()] * horizon, columns=df.columns)
        return pd.concat([df, pad], ignore_index=True)

    def learn_frame(self) -> CausalFrame:
        """The data the current graph was discovered on."""
        if self.graph_version == 1 and self.discovery_frame is not None:
            return self.discovery_frame
        return self.frame(self.relearn_from)

    def graph_score(self, graph: DiscoveredGraph | None = None) -> dict[str, Any]:
        """Directed summary-graph score against the truth of the current regime."""
        ev = evaluate_graph(graph or self.graph, list(truth_edges(self.sim.params)))
        return {
            "f1": ev.f1,
            "precision": ev.directed.precision,
            "recall": ev.directed.recall,
            "shd": ev.shd,
            "regime": self.sim.regime,
        }

    def _annotate(
        self, key: tuple[str, str], row: dict[str, Any], status: str, bench: dict, truth: set
    ) -> dict[str, Any]:
        info = bench.get(key, {}) if status != "removed" else {}
        boot = info.get("bootstrap")
        if boot:
            confidence, basis, stability = boot["confidence"], "bootstrap", boot["stability"]
        else:
            sup = row["support"]
            confidence = (
                "high" if sup >= STABILITY_HIGH else "medium" if sup >= STABILITY_MEDIUM else "low"
            )
            basis, stability = "window_support", sup
        refutation = None
        if status != "removed":
            refutation = self.refutations.get((self.graph_version, *key)) or info.get("refutation")
        return row | {
            "status": status,
            "confidence": confidence,
            "confidence_basis": basis,
            "stability": stability,
            "direction_agreement": boot["direction_agreement"] if boot else None,
            "refutation": refutation,
            "in_truth": key in truth,
        }

    def graph_view(self) -> dict[str, Any]:
        current = _edge_rows(self.graph)
        previous = _edge_rows(self.previous_graph) if self.previous_graph else {}
        bench = (
            benchmark_edge_confidence(self.seed)
            if not self.fast and self.graph_version == 1
            else {}
        )
        truth = {(p, c) for p, c, _ in truth_edges(self.sim.params) if p != c}
        edges = []
        for key, row in current.items():
            if key in self.retained:
                status = "retained"
            elif previous and key not in previous:
                status = "added"
            else:
                status = "kept"
            edges.append(self._annotate(key, row, status, bench, truth))
        for key, row in previous.items():
            if key not in current:
                edges.append(self._annotate(key, row, "removed", bench, truth))
        return {
            "version": self.graph_version,
            "score": self.graph_score(),
            "nodes": [
                {
                    "id": v,
                    "role": "event"
                    if v in EVENT_VARIABLES
                    else "outcome"
                    if v == OUTCOME
                    else "metric",
                }
                for v in VARIABLE_NAMES
            ],
            "edges": sorted(edges, key=lambda e: (e["source"], e["target"])),
        }

    def header(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "time": self.now,
            "regime": self.sim.regime,
            "regimes": [r.to_dict() for r in self.sim.regimes],
            "active_events": [e.to_dict() for e in self.sim.active_events()],
            "events": [e.to_dict() for e in self.sim.events],
            "graph_version": self.graph_version,
            "drift": self.last_drift,
            "background_rate": self.background_rate,
        }

    def state(self, tail: int) -> dict[str, Any]:
        return self.header() | {
            "rows": self.rows[-tail:] if tail else [],
            "graph": self.graph_view(),
            "fast": self.fast,
        }


sessions: BoundedStore[Session] = BoundedStore(max_items=8)


def _session(sid: str) -> Session:
    s = sessions.get(sid)
    if s is None:
        raise HTTPException(404, f"Unknown session {sid!r}")
    return s


# --- request models -----------------------------------------------------------------------


SEED_MAX = 2**32 - 1  # numpy seeds must fit in an unsigned 32-bit integer


class SessionRequest(BaseModel):
    seed: int | None = Field(None, ge=0, le=SEED_MAX)
    fast: bool = Field(False, description="Smaller training setup (tests, quick demos)")
    background_rate: float = Field(
        0.0, ge=0, le=48, description="Random background incidents per simulated day"
    )


class StepRequest(BaseModel):
    n: int = Field(10, ge=1, le=1440)


class InjectRequest(BaseModel):
    kind: Literal["deploy", "config_push", "traffic_spike"]
    magnitude: float = Field(1.0, gt=0, le=1)
    duration: int = Field(60, ge=1, le=1440)
    delay: int = Field(0, ge=0, le=1440)
    label: str = ""


class RegimeRequest(BaseModel):
    shift: str | None = Field("cache_bypass_cpu_db", description="Shift name, or null = base")


class RelearnRequest(BaseModel):
    force: bool = Field(False, description="Re-learn on recent data even without drift")
    window: int = Field(2880, ge=720, le=20160, description="Recent minutes used when forced")


class InterventionIn(BaseModel):
    variable: str
    value: float


class LiveWhatIfRequest(BaseModel):
    interventions: list[InterventionIn] = Field(..., min_length=1)
    horizon: int = Field(60, ge=5, le=720)
    n_runs: int = Field(20, ge=1, le=200)
    uncertainty: bool = False
    ensemble_size: int = Field(3, ge=2, le=10)
    compare_truth: bool = False
    truth_runs: int = Field(10, ge=1, le=100)


class LiveRecommendRequest(BaseModel):
    target: float = Field(0.05, gt=0, lt=1)
    horizon: int = Field(60, ge=5, le=720)
    n_runs: int = Field(20, ge=1, le=200)
    compare_naive: bool = True
    judge: bool = False
    judge_runs: int = Field(10, ge=1, le=100)


# --- routes -------------------------------------------------------------------------------


@router.get("/levers")
def levers() -> list[dict[str, Any]]:
    from causaltwin.recommend import DEFAULT_LEVERS

    return [
        {
            "variable": lv.variable,
            "kind": lv.kind,
            "action": lv.action,
            "base_cost": lv.base_cost,
            "lower": lv.lower,
            "upper": lv.upper,
        }
        for lv in DEFAULT_LEVERS
    ]


@router.get("/regimes")
def regimes() -> list[dict[str, Any]]:
    out = []
    base = set(truth_edges(DEFAULT_PARAMS))
    for name, params in REGIME_SHIFTS.items():
        after = set(truth_edges(params))
        out.append(
            {
                "name": name,
                "adds": [list(e) for e in sorted(after - base)],
                "removes": [list(e) for e in sorted(base - after)],
            }
        )
    return out


@router.post("/live/session")
def create_session(req: SessionRequest) -> dict[str, Any]:
    seed = get_settings().random_seed if req.seed is None else req.seed
    learned = learned_for(seed, req.fast)
    s = Session(
        id=f"live_{uuid.uuid4().hex[:10]}",
        seed=seed,
        fast=req.fast,
        sim=StreamingSimulator(seed),
        graph=learned.graph,
        model=learned.model,
        train_frame=learned.train_frame,
        discovery_frame=learned.discovery_frame,
    )
    s.initial_score = s.graph_score()
    s.step(PREROLL)  # quiet pre-roll: the drift detector's reference period
    s.background_rate = req.background_rate
    sessions.put(s.id, s)
    return s.state(tail=720)


@router.get("/live/{sid}")
def get_session(sid: str, tail: int = Query(720, ge=0, le=20160)) -> dict[str, Any]:
    s = _session(sid)
    with s.lock:
        return s.state(tail)


@router.post("/live/{sid}/step")
def step(sid: str, req: StepRequest) -> dict[str, Any]:
    s = _session(sid)
    with s.lock:
        rows = s.step(req.n)
        return s.header() | {"rows": rows}


@router.get("/live/{sid}/stream")
def stream(
    sid: str,
    interval_ms: int = Query(250, ge=0, le=10000),
    steps: int = Query(5, ge=1, le=120),
    max_ticks: int = Query(2400, ge=1, le=100000),
) -> StreamingResponse:
    s = _session(sid)

    def ticks() -> Iterator[str]:
        for _ in range(max_ticks):
            with s.lock:
                rows = s.step(steps)
                payload = s.header() | {"rows": rows}
            yield f"event: tick\ndata: {json.dumps(payload)}\n\n"
            if interval_ms:
                time.sleep(interval_ms / 1000)
        yield f"event: end\ndata: {json.dumps({'time': s.now})}\n\n"

    return StreamingResponse(
        ticks(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/live/{sid}/inject")
def inject(sid: str, req: InjectRequest) -> dict[str, Any]:
    s = _session(sid)
    with s.lock:
        start = s.now + req.delay
        event = Event(req.kind, start, start + req.duration, req.magnitude, req.label or "injected")
        s.sim.add_event(event)
        return s.header() | {"event": event.to_dict()}


@router.post("/live/{sid}/regime")
def regime(sid: str, req: RegimeRequest) -> dict[str, Any]:
    s = _session(sid)
    if req.shift is not None and req.shift not in REGIME_SHIFTS:
        raise HTTPException(422, f"Unknown shift {req.shift!r}; available: {sorted(REGIME_SHIFTS)}")
    with s.lock:
        params = REGIME_SHIFTS[req.shift] if req.shift else DEFAULT_PARAMS
        s.sim.set_regime(req.shift, params)
        return s.header()


@router.post("/live/{sid}/relearn")
def relearn(sid: str, req: RelearnRequest) -> dict[str, Any]:
    """Drift scan over the history since the last re-learn; re-learn on drift or ``force``.

    Status: ``insufficient_data`` | ``stable`` | ``drift_detected`` (not yet enough
    post-change data) | ``relearned`` | ``relearned_forced``.
    """
    from causaltwin.confidence import DriftDetector, monitor

    s = _session(sid)
    with s.lock:
        base = s.relearn_from
        history = s.frame(base)
        detector = DriftDetector()
        report = None
        if len(history) >= detector.reference_len + detector.window:
            report = monitor(s.model, s.graph, history, detector, regressor=s.model.regressor)

        status = report.status if report else "insufficient_data"
        changed = list(report.scan.changed_nodes) if report else []
        drift_point = (
            base + report.scan.change_point
            if report is not None and report.scan.change_point is not None
            else None
        )
        new_graph = new_model = None
        relearn_point = None
        if report is not None and report.status == "relearned":
            new_graph, new_model, relearn_point = report.new_graph, report.new_model, drift_point
        elif req.force:
            relearn_point = max(0, len(s.rows) - req.window)
            recent = s.frame(relearn_point)
            new_graph = discover(recent)
            new_model = StructuralModel.fit(recent, new_graph, s.model.regressor, seed=s.seed)
            status = "relearned_forced"

        added: list[list[str]] = []
        removed: list[list[str]] = []
        retained: set[tuple[str, str]] = set()
        if new_graph is not None:
            new_graph, retained = retain_unobserved(s.graph, new_graph)
            if retained:
                recent = s.frame(relearn_point)
                new_model = StructuralModel.fit(recent, new_graph, s.model.regressor, seed=s.seed)
            old, new = s.graph.directed_summary(), new_graph.directed_summary()
            added = [list(e) for e in sorted(new - old)]
            removed = [list(e) for e in sorted(old - new)]
            s.previous_graph, s.graph, s.model = s.graph, new_graph, new_model
            s.graph_version += 1
            s.relearn_from = relearn_point
            s.retained = retained
            s.ensembles.clear()

        s.last_drift = {
            "status": status,
            "time": s.now,
            "change_point": drift_point,
            "changed_nodes": changed,
        }
        return s.header() | {
            "status": status,
            "change_point": drift_point,
            "detected_at": base + report.scan.detected_at
            if report is not None and report.scan.detected_at is not None
            else None,
            "changed_nodes": changed,
            "edges_added": added,
            "edges_removed": removed,
            "edges_retained": [list(e) for e in sorted(retained)],
            "unobserved": sorted(new_graph.dropped) if new_graph is not None else [],
            "graph": s.graph_view(),
        }


def check_interventions(interventions: list[InterventionIn]) -> None:
    """422 for an unknown variable, the outcome, a repeated variable or an out-of-range value."""
    names = [iv.variable for iv in interventions]
    unknown = [n for n in names if n not in VARIABLE_NAMES]
    if unknown:
        raise HTTPException(422, f"Unknown variable(s): {unknown}")
    if OUTCOME in names:
        raise HTTPException(422, f"{OUTCOME!r} is the outcome being predicted and cannot be set")
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        raise HTTPException(422, f"Each variable can be set once; repeated: {repeated}")
    for iv in interventions:
        lo, hi = DOMAINS[iv.variable]
        if not lo <= iv.value <= hi:
            raise HTTPException(
                422, f"do({iv.variable} = {iv.value:g}) is outside its range [{lo:g}, {hi:g}]"
            )


def _mean_trajectory(values: np.ndarray) -> list[float]:
    return [round(float(x), 5) for x in values]


@router.post("/live/{sid}/whatif")
def live_whatif(sid: str, req: LiveWhatIfRequest) -> dict[str, Any]:
    s = _session(sid)
    check_interventions(req.interventions)
    with s.lock:
        t, h = s.now, req.horizon
        ctx = s.context(h)
        ivs = [Intervention(iv.variable, iv.value, t, t + h) for iv in req.interventions]
        obs, intv = s.model.rollout_many(ctx, [(), ivs], t, t + h, req.n_runs, s.seed + t)
        window = (t, t + h)
        out: dict[str, Any] = s.header() | {
            "window": list(window),
            "interventions": [iv.model_dump() for iv in req.interventions],
            "learned": {
                "observed": obs.outage_probability(window),
                "intervened": intv.outage_probability(window),
            },
            "trajectories": {
                v: {
                    "learned_observed": _mean_trajectory(obs.mean_trajectory(v, window)),
                    "learned_intervened": _mean_trajectory(intv.mean_trajectory(v, window)),
                }
                for v in ("api_latency_ms", "error_rate", "db_connections")
            },
        }
        out["learned"]["effect"] = out["learned"]["observed"] - out["learned"]["intervened"]

        if req.uncertainty:
            from causaltwin.confidence import ModelEnsemble, effect_interval

            if req.ensemble_size not in s.ensembles:
                if s.graph_version == 1:
                    # The original graph's ensemble is shared and cached (and can be built
                    # into the image), since fitting it is the slow part of an interval.
                    s.ensembles[req.ensemble_size] = ensemble_for(s.seed, s.fast, req.ensemble_size)
                else:
                    s.ensembles[req.ensemble_size] = ModelEnsemble.fit(
                        s.frame(s.relearn_from),
                        s.graph,
                        k=req.ensemble_size,
                        regressor=s.model.regressor,
                        seed=s.seed,
                    )
            out["interval"] = effect_interval(
                s.model,
                s.ensembles[req.ensemble_size],
                ctx,
                ivs,
                window,
                start=t,
                n_runs=req.n_runs,
                seed=s.seed + t,
            ).to_dict()

        if req.compare_truth:
            seeds = [s.seed * 1000 + t + i for i in range(req.truth_runs)]
            sim_ivs = [SimIntervention(iv.variable, iv.value, t, t + h) for iv in req.interventions]
            p_obs, runs_obs = outage_probability_forks(s.sim, h, [], seeds)
            p_do, runs_do = outage_probability_forks(s.sim, h, sim_ivs, seeds)
            out["truth"] = {"observed": p_obs, "intervened": p_do, "effect": p_obs - p_do}
            for v in out["trajectories"]:
                out["trajectories"][v]["truth_observed"] = _mean_trajectory(
                    np.mean([[r[v] for r in run] for run in runs_obs], axis=0)
                )
                out["trajectories"][v]["truth_intervened"] = _mean_trajectory(
                    np.mean([[r[v] for r in run] for run in runs_do], axis=0)
                )
        return out


@router.post("/live/{sid}/recommend")
def live_recommend(sid: str, req: LiveRecommendRequest) -> dict[str, Any]:
    from causaltwin.baseline import NaiveBaseline
    from causaltwin.recommend import classify, recommend

    s = _session(sid)
    with s.lock:
        t, h = s.now, req.horizon
        ctx = s.context(h)
        window = (max(0, t - 15), t + h)
        causal = recommend(
            s.model, ctx, window, req.target, n_runs=req.n_runs, seed=s.seed + t, decision_time=t
        )
        recs = [causal]
        naive = None
        if req.compare_naive:
            if s.baseline is None:
                s.baseline = NaiveBaseline.fit(s.train_frame, seed=s.seed)
            naive = s.baseline.recommend(ctx, window, req.target, decision_time=t)
            recs.append(naive)

        verdicts = None
        if req.judge:
            seeds = [s.seed * 1000 + t + i for i in range(req.judge_runs)]
            before, _ = outage_probability_forks(s.sim, h, [], seeds)
            verdicts = []
            for r in recs:
                if r.best is None:
                    after = before
                else:
                    sim_ivs = [SimIntervention(v, x, t, t + h) for v, x in r.best.settings]
                    after, _ = outage_probability_forks(s.sim, h, sim_ivs, seeds)
                verdicts.append(
                    {
                        "method": r.method,
                        "true_risk_before": round(before, 4),
                        "true_risk_after": round(after, 4),
                        "verdict": classify(before, after, req.target),
                    }
                )
        s.court.append(
            {
                "time": t,
                "action": " + ".join(causal.best.actions) if causal.best else None,
                "cost": causal.best.cost if causal.best else 0.0,
                "risk_before": causal.risk_before,
                "risk_after": causal.risk_after,
                "naive_action": " + ".join(naive.best.actions) if naive and naive.best else None,
                "verdicts": {v["method"]: v for v in verdicts} if verdicts else None,
            }
        )
        return s.header() | {
            "window": [t, t + h],
            "causal": causal.to_dict(),
            "naive": naive.to_dict() if naive else None,
            "verdicts": verdicts,
        }


# --- inspector, narrative and scoreboard ----------------------------------------------


class RefuteRequest(BaseModel):
    source: str
    target: str
    num_simulations: int = Field(10, ge=5, le=100)


@router.post("/live/{sid}/refute")
def live_refute(sid: str, req: RefuteRequest) -> dict[str, Any]:
    """DoWhy refutation of one edge of the current graph on the data it was learned from.

    Runs outside the session lock (it takes seconds), so streaming continues meanwhile.
    """
    from causaltwin.confidence import refute_edge

    s = _session(sid)
    with s.lock:
        lags = [
            lk.lag
            for lk in s.graph.cross_links()
            if (lk.source, lk.target) == (req.source, req.target) and lk.kind == "directed"
        ]
        if not lags:
            raise HTTPException(
                404, f"No directed edge {req.source} -> {req.target} in the current graph"
            )
        version, graph, data = s.graph_version, s.graph, s.learn_frame()
    result = refute_edge(
        data, graph, req.source, req.target, min(lags), s.seed, req.num_simulations
    ).to_dict() | {"source_of_result": "live", "graph_version": version}
    with s.lock:
        s.refutations[(version, req.source, req.target)] = result
    return result


def _robust_spread(values: np.ndarray) -> float:
    mad = float(np.median(np.abs(values - np.median(values))))
    return 1.4826 * mad if mad > 0 else float(values.std()) or 1e-9


RECENT_EVENT_MIN = 120  # an event that ended this recently still frames the narrative


def narrative_facts(s: Session) -> NarrativeFacts:
    """Everything the narrative may say, taken from the session (no model calls)."""
    from causaltwin.explain.facts import abnormal_metrics, causal_paths, clock

    t = s.now
    reference = pd.DataFrame(s.rows[:PREROLL])
    last = pd.DataFrame(s.rows[-5:])
    hour = pd.DataFrame(s.rows[-60:])
    now = {m: round(float(last[m].mean()), 4) for m in METRICS}
    normal = {m: round(float(reference[m].median()), 4) for m in METRICS}
    spread = {m: round(_robust_spread(reference[m].to_numpy(float)), 6) for m in METRICS}
    abnormal = abnormal_metrics(now, normal, spread)

    def event_fact(e: Event) -> dict[str, Any]:
        return e.to_dict() | {
            "elapsed_min": max(0, t - e.start),
            "remaining_min": max(0, e.end - t),
            "ended_min_ago": max(0, t - e.end),
        }

    active = [event_fact(e) for e in s.sim.active_events()]
    recent = [
        event_fact(e)
        for e in s.sim.events
        if e.end <= t and t - e.end <= RECENT_EVENT_MIN and e.start < t
    ]
    sources = sorted({e["kind"] for e in (active or recent)})
    court = None
    since = min((e["start"] for e in active + recent), default=None)
    if s.court and since is not None and s.court[-1]["time"] >= since:
        court = s.court[-1] | {"clock": clock(s.court[-1]["time"])}
    return {
        "time": t,
        "clock": clock(t),
        "regime": s.sim.regime,
        "graph_version": s.graph_version,
        "outage_now": bool(s.rows[-1]["outage"] > 0.5),
        "outage_share_hour": round(float((hour["outage"] > 0.5).mean()), 4),
        "active_events": active,
        "recent_events": recent,
        "metrics_now": now,
        "metrics_normal": normal,
        "metrics_spread": spread,
        "abnormal": abnormal,
        "paths": causal_paths(sorted(s.graph.directed_summary()), sources, via=abnormal),
        "drift": s.last_drift,
        "court": court,
    }  # type: ignore[return-value]


@router.get("/live/{sid}/narrative")
def live_narrative(sid: str) -> dict[str, Any]:
    """Grounded incident narrative; ``mode`` says how the text was produced and
    ``grounding`` whether every number and variable in it traces back to ``facts``."""
    from causaltwin.explain import explain

    s = _session(sid)
    with s.lock:
        facts = narrative_facts(s)
    cfg = get_settings()
    return (
        {"time": facts["time"]}
        | explain(
            facts,
            mode=cfg.narration_mode,
            provider=cfg.llm_provider,
            api_key=cfg.llm_api_key,
            model=cfg.llm_model,
        )
        | {"facts": facts}
    )


def session_scoreboard(s: Session) -> dict[str, Any]:
    tallies: dict[str, dict[str, int]] = {}
    for entry in s.court:
        for method, v in (entry["verdicts"] or {}).items():
            row = tallies.setdefault(
                method,
                {"prevented": 0, "mitigated": 0, "trap": 0, "ineffective": 0, "no_incident": 0},
            )
            row[v["verdict"]] += 1
    live_rows = s.rows[PREROLL:]
    return {
        "id": s.id,
        "time": s.now,
        "fast": s.fast,
        "graph_score": s.graph_score(),
        "initial_graph_score": s.initial_score,
        "relearns": s.graph_version - 1,
        "drift": s.last_drift,
        "court_runs": len(s.court),
        "judged_runs": sum(1 for e in s.court if e["verdicts"]),
        "verdicts": tallies,
        "incidents": {
            "injected": sum(1 for e in s.sim.events if e.label != "background"),
            "background": sum(1 for e in s.sim.events if e.label == "background"),
        },
        "outage_minutes": int(sum(r["outage"] > 0.5 for r in live_rows)),
        "streamed_minutes": len(live_rows),
    }


@router.get("/scoreboard")
def scoreboard(sid: str | None = None) -> dict[str, Any]:
    """Published evaluation headline numbers, plus this session's live results if ``sid``."""
    out: dict[str, Any] = {"benchmark": benchmark_scoreboard(), "session": None}
    if sid:
        s = _session(sid)
        with s.lock:
            out["session"] = session_scoreboard(s)
    return out
