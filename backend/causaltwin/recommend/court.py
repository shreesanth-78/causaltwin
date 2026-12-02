"""Intervention Court: judge recommendations in the ground-truth simulator over N seeded
incidents (methodology section 4.4).

Isolation: recommenders only receive the observed telemetry of run 0 *before the decision
time* (``optimizer.known_at``). The true simulator is consulted only here, in :func:`judge`,
after every recommendation has been made.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from causaltwin.ingest import from_simulation
from causaltwin.model import StructuralModel
from causaltwin.recommend.levers import ROOT_CAUSES
from causaltwin.recommend.optimizer import (
    DEFAULT_TARGET,
    DETECTION_DELAY,
    Recommendation,
    recommend,
)
from causaltwin.simulator import Intervention as SimIntervention
from causaltwin.simulator import Scenario, get_scenario, simulate

INCIDENT_SCENARIOS: tuple[str, ...] = ("bad_deploy", "config_push", "traffic_spike", "compound")
NO_EFFECT = 0.02
MITIGATED = 0.5


def make_incident(scenario: str, seed: int, max_shift: int = 60) -> Scenario:
    """Jittered copy of a built-in incident: magnitudes x U(0.8, 1.0), events (and the
    incident window) shifted together by up to ``max_shift`` minutes."""
    template = get_scenario(scenario)
    if template.incident_window is None:
        raise ValueError(f"Scenario {scenario!r} has no incident window")
    rng = np.random.default_rng(seed)
    shift = int(rng.integers(-max_shift, max_shift + 1))
    events = tuple(
        replace(
            ev,
            start=ev.start + shift,
            end=ev.end + shift,
            magnitude=round(float(min(1.0, ev.magnitude * rng.uniform(0.8, 1.0))), 4),
        )
        for ev in template.events
    )
    a, b = template.incident_window
    return Scenario(
        name=f"{scenario}-{seed}",
        events=events,
        n_steps=template.n_steps,
        description=template.description,
        incident_window=(a + shift, b + shift),
    )


@dataclass(frozen=True)
class Verdict:
    method: str
    incident: str
    scenario: str
    seed: int
    levers: tuple[str, ...]
    settings: tuple[tuple[str, float], ...]
    cost: float
    predicted_risk_before: float
    predicted_risk_after: float
    true_risk_before: float
    true_risk_after: float
    verdict: str
    root_cause: bool
    window: tuple[int, int] = (0, 0)  # judged span = [decision time, incident end)

    @property
    def true_reduction(self) -> float:
        return self.true_risk_before - self.true_risk_after

    @property
    def relative_reduction(self) -> float:
        if self.true_risk_before <= 0:
            return 0.0
        return self.true_reduction / self.true_risk_before

    def to_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "incident": self.incident,
            "scenario": self.scenario,
            "seed": self.seed,
            "window": list(self.window),
            "levers": list(self.levers),
            "settings": [{"variable": v, "value": round(x, 4)} for v, x in self.settings],
            "cost": round(self.cost, 4),
            "predicted_risk_before": round(self.predicted_risk_before, 4),
            "predicted_risk_after": round(self.predicted_risk_after, 4),
            "true_risk_before": round(self.true_risk_before, 4),
            "true_risk_after": round(self.true_risk_after, 4),
            "true_reduction": round(self.true_reduction, 4),
            "verdict": self.verdict,
            "root_cause": self.root_cause,
        }


def classify(before: float, after: float, target: float = DEFAULT_TARGET) -> str:
    """Verdict from the true risk without action (``before``) and with it (``after``).

    ``no_incident``: the incident never breached the target over the judged span without
    any action (true ``P(outage) <= target``), so there was nothing to prevent.
    """
    if before <= target:
        return "no_incident"
    if after <= target:
        return "prevented"
    reduction = before - after
    if reduction < NO_EFFECT:
        return "trap"
    if before > 0 and reduction / before >= MITIGATED:
        return "mitigated"
    return "ineffective"


def judge(
    rec: Recommendation,
    incident: Scenario,
    scenario: str,
    seed: int,
    true_before: float,
    n_runs: int = 30,
    target: float = DEFAULT_TARGET,
) -> Verdict:
    """Apply ``rec`` in the true simulator over its action window and classify the outcome.

    ``true_before`` must be the no-action true risk over the same window (``rec.window``).
    """
    window = rec.window
    if rec.best is None:
        after = true_before
        settings: tuple[tuple[str, float], ...] = ()
        cost = 0.0
    else:
        ivs = [SimIntervention(v, x, window[0], window[1]) for v, x in rec.best.settings]
        after = simulate(incident, seed, n_runs, ivs).outage_probability(window)
        settings = rec.best.settings
        cost = rec.best.cost
    levers = tuple(v for v, _ in settings)
    return Verdict(
        method=rec.method,
        incident=incident.name,
        scenario=scenario,
        seed=seed,
        levers=levers,
        settings=settings,
        cost=cost,
        predicted_risk_before=rec.risk_before,
        predicted_risk_after=rec.risk_after,
        true_risk_before=true_before,
        true_risk_after=after,
        verdict=classify(true_before, after, target),
        root_cause=bool(set(levers) & ROOT_CAUSES.get(scenario, frozenset())),
        window=(int(window[0]), int(window[1])),
    )


@dataclass(frozen=True)
class MethodSummary:
    method: str
    n: int
    n_no_incident: int
    prevention_rate: float
    mitigation_rate: float
    trap_rate: float
    mean_true_reduction: float
    mean_relative_reduction: float
    mean_cost: float
    root_cause_rate: float
    lever_counts: dict[str, int]

    def to_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "n": self.n,
            "n_no_incident": self.n_no_incident,
            "prevention_rate": round(self.prevention_rate, 4),
            "mitigation_rate": round(self.mitigation_rate, 4),
            "trap_rate": round(self.trap_rate, 4),
            "mean_true_reduction": round(self.mean_true_reduction, 4),
            "mean_relative_reduction": round(self.mean_relative_reduction, 4),
            "mean_cost": round(self.mean_cost, 4),
            "root_cause_rate": round(self.root_cause_rate, 4),
            "lever_counts": self.lever_counts,
        }


def summarise(method: str, verdicts: Sequence[Verdict]) -> MethodSummary:
    """Rates over incidents that actually breached the target (``no_incident`` excluded)."""
    skipped = sum(v.verdict == "no_incident" for v in verdicts)
    active = [v for v in verdicts if v.verdict != "no_incident"]
    n = len(active)
    if n == 0:
        return MethodSummary(method, 0, skipped, 0, 0, 0, 0, 0, 0, 0, {})
    counts: dict[str, int] = defaultdict(int)
    for v in active:
        counts["+".join(v.levers) or "none"] += 1
    return MethodSummary(
        method=method,
        n=n,
        n_no_incident=skipped,
        prevention_rate=sum(v.verdict == "prevented" for v in active) / n,
        mitigation_rate=sum(v.verdict in ("prevented", "mitigated") for v in active) / n,
        trap_rate=sum(v.verdict == "trap" for v in active) / n,
        mean_true_reduction=float(np.mean([v.true_reduction for v in active])),
        mean_relative_reduction=float(np.mean([v.relative_reduction for v in active])),
        mean_cost=float(np.mean([v.cost for v in active])),
        root_cause_rate=sum(v.root_cause for v in active) / n,
        lever_counts=dict(sorted(counts.items(), key=lambda kv: -kv[1])),
    )


@dataclass(frozen=True)
class IncidentCounts:
    total_incidents: int
    evaluated_incidents: int
    no_incident_count: int

    def to_dict(self) -> dict[str, int]:
        return {
            "total_incidents": self.total_incidents,
            "evaluated_incidents": self.evaluated_incidents,
            "no_incident_count": self.no_incident_count,
        }


@dataclass(frozen=True)
class CourtReport:
    seeds: tuple[int, ...]
    scenarios: tuple[str, ...]
    target: float
    verdicts: tuple[Verdict, ...]
    detection_delay: int = DETECTION_DELAY

    def methods(self) -> list[str]:
        return sorted({v.method for v in self.verdicts})

    def counts(self, scenario: str | None = None) -> IncidentCounts:
        """Incident-level counts. ``no_incident`` depends only on the no-action true risk,
        so it is the same for every method."""
        by_incident: dict[str, bool] = {}
        for v in self.verdicts:
            if scenario is None or v.scenario == scenario:
                by_incident[v.incident] = v.verdict == "no_incident"
        total = len(by_incident)
        skipped = sum(by_incident.values())
        return IncidentCounts(total, total - skipped, skipped)

    def summary(self, scenario: str | None = None) -> dict[str, MethodSummary]:
        rows = [v for v in self.verdicts if scenario is None or v.scenario == scenario]
        return {m: summarise(m, [v for v in rows if v.method == m]) for m in self.methods()}

    def to_dict(self) -> dict[str, object]:
        return {
            "seeds": list(self.seeds),
            "scenarios": list(self.scenarios),
            "target": self.target,
            "detection_delay": self.detection_delay,
            **self.counts().to_dict(),
            "overall": {m: s.to_dict() for m, s in self.summary().items()},
            "by_scenario": {
                sc: {
                    **self.counts(sc).to_dict(),
                    "methods": {m: s.to_dict() for m, s in self.summary(sc).items()},
                }
                for sc in self.scenarios
            },
            "verdicts": [v.to_dict() for v in self.verdicts],
        }


# --- running the court -----------------------------------------------------------------

_WORKER: dict[str, object] = {}


def _init_worker(model: StructuralModel, baseline) -> None:
    _WORKER["model"] = model
    _WORKER["baseline"] = baseline


def _court_incident(
    model: StructuralModel,
    baseline,
    scenario: str,
    seed: int,
    target: float,
    n_runs_model: int,
    n_runs_judge: int,
    detection_delay: int,
) -> list[Verdict]:
    incident = make_incident(scenario, seed)
    window = incident.incident_window
    t_d = window[0] + detection_delay
    observed = simulate(incident, seed, n_runs_judge)
    context = from_simulation(observed, run=0)

    # 1. Decide (observed telemetry only; see optimizer.known_at).
    recs = [
        recommend(model, context, window, target, n_runs=n_runs_model, seed=seed, decision_time=t_d)
    ]
    if baseline is not None:
        recs.append(baseline.recommend(context, window, target, decision_time=t_d))

    # 2. Judge in the true simulator.
    true_before = observed.outage_probability((t_d, window[1]))
    return [judge(r, incident, scenario, seed, true_before, n_runs_judge, target) for r in recs]


def _court_task(args: tuple) -> list[Verdict]:
    return _court_incident(_WORKER["model"], _WORKER["baseline"], *args)


def run_court(
    model: StructuralModel,
    baseline=None,
    scenarios: Sequence[str] = INCIDENT_SCENARIOS,
    n_seeds: int = 10,
    base_seed: int | None = None,
    target: float = DEFAULT_TARGET,
    n_runs_model: int = 20,
    n_runs_judge: int = 30,
    detection_delay: int = DETECTION_DELAY,
    workers: int = 1,
) -> CourtReport:
    """Recommend with the causal optimizer (and the naive baseline, if given) on every
    seeded incident and judge each recommendation in the true simulator.

    Incidents are independent, so ``workers > 1`` runs them in parallel processes; the
    report is identical for any number of workers.
    """
    if base_seed is None:
        from causaltwin.config import get_settings

        base_seed = get_settings().random_seed
    if detection_delay < 1:
        raise ValueError("detection_delay must be >= 1")
    seeds = tuple(base_seed + i for i in range(n_seeds))
    tasks = [
        (scenario, seed, target, n_runs_model, n_runs_judge, detection_delay)
        for scenario in scenarios
        for seed in seeds
    ]
    if workers <= 1 or len(tasks) <= 1:
        results = [_court_incident(model, baseline, *task) for task in tasks]
    else:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(
            max_workers=min(workers, len(tasks)),
            initializer=_init_worker,
            initargs=(model, baseline),
        ) as pool:
            results = list(pool.map(_court_task, tasks))
    verdicts = tuple(v for batch in results for v in batch)
    return CourtReport(seeds, tuple(scenarios), target, verdicts, detection_delay)
