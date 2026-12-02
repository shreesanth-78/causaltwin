"""Intervention Court: judge recommendations in the ground-truth simulator over N seeded
incidents (methodology section 4.4)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from causaltwin.ingest import from_simulation
from causaltwin.model import StructuralModel
from causaltwin.recommend.levers import ROOT_CAUSES
from causaltwin.recommend.optimizer import DEFAULT_TARGET, Recommendation, recommend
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
    if before <= target:
        return "no_incident"  # the incident never breached the target; nothing to prevent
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
    """Apply ``rec`` in the true simulator and classify the outcome."""
    window = incident.incident_window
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
class CourtReport:
    seeds: tuple[int, ...]
    scenarios: tuple[str, ...]
    target: float
    verdicts: tuple[Verdict, ...]

    def methods(self) -> list[str]:
        return sorted({v.method for v in self.verdicts})

    def summary(self, scenario: str | None = None) -> dict[str, MethodSummary]:
        rows = [v for v in self.verdicts if scenario is None or v.scenario == scenario]
        return {m: summarise(m, [v for v in rows if v.method == m]) for m in self.methods()}

    def to_dict(self) -> dict[str, object]:
        return {
            "seeds": list(self.seeds),
            "scenarios": list(self.scenarios),
            "target": self.target,
            "overall": {m: s.to_dict() for m, s in self.summary().items()},
            "by_scenario": {
                sc: {m: s.to_dict() for m, s in self.summary(sc).items()} for sc in self.scenarios
            },
            "verdicts": [v.to_dict() for v in self.verdicts],
        }


def run_court(
    model: StructuralModel,
    baseline=None,
    scenarios: Sequence[str] = INCIDENT_SCENARIOS,
    n_seeds: int = 10,
    base_seed: int | None = None,
    target: float = DEFAULT_TARGET,
    n_runs_model: int = 20,
    n_runs_judge: int = 30,
) -> CourtReport:
    """Recommend with the causal optimizer (and the naive baseline, if given) on every
    seeded incident and judge each recommendation in the true simulator."""
    if base_seed is None:
        from causaltwin.config import get_settings

        base_seed = get_settings().random_seed
    seeds = tuple(base_seed + i for i in range(n_seeds))
    verdicts: list[Verdict] = []
    for scenario in scenarios:
        for seed in seeds:
            incident = make_incident(scenario, seed)
            window = incident.incident_window
            observed = simulate(incident, seed, n_runs_judge)
            true_before = observed.outage_probability(window)
            context = from_simulation(observed, run=0)
            recs = [recommend(model, context, window, target, n_runs=n_runs_model, seed=seed)]
            if baseline is not None:
                recs.append(baseline.recommend(context, window, target))
            for rec in recs:
                verdicts.append(
                    judge(rec, incident, scenario, seed, true_before, n_runs_judge, target)
                )
    return CourtReport(seeds, tuple(scenarios), target, tuple(verdicts))
