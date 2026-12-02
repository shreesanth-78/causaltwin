"""Compare learned ``do()`` predictions with the ground-truth simulator (methodology 3.4)."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from causaltwin.ingest import from_simulation
from causaltwin.model.structural import StructuralModel

# The interventions of methodology section 1.8, per incident scenario.
DEFAULT_CASES: tuple[tuple[str, dict[str, float]], ...] = (
    ("bad_deploy", {"deploy": 0.0}),
    ("bad_deploy", {"memory_util": 55.0}),
    ("bad_deploy", {"gc_pause_ms": 10.0}),
    ("bad_deploy", {"cpu_util": 50.0}),
    ("bad_deploy", {"db_connections": 60.0}),
    ("config_push", {"config_push": 0.0}),
    ("config_push", {"cache_hit_rate": 0.9}),
    ("config_push", {"db_connections": 60.0}),
    ("traffic_spike", {"traffic_spike": 0.0}),
    ("traffic_spike", {"db_connections": 60.0}),
    ("traffic_spike", {"cpu_util": 50.0}),
    ("compound", {"config_push": 0.0}),
    ("compound", {"traffic_spike": 0.0}),
    ("compound", {"db_connections": 60.0}),
)

NO_EFFECT = 0.02  # |delta| below this counts as "no effect" for direction accuracy
WARMUP = 60


@dataclass(frozen=True)
class CaseResult:
    scenario: str
    interventions: dict[str, float]
    window: tuple[int, int]
    truth_p_observed: float
    truth_p_do: float
    learned_p_observed: float
    learned_p_do: float
    latency_mae: float

    @property
    def truth_effect(self) -> float:
        return self.truth_p_observed - self.truth_p_do

    @property
    def learned_effect(self) -> float:
        return self.learned_p_observed - self.learned_p_do

    @property
    def abs_error_do(self) -> float:
        return abs(self.learned_p_do - self.truth_p_do)

    @property
    def abs_error_effect(self) -> float:
        return abs(self.learned_effect - self.truth_effect)

    @property
    def direction_correct(self) -> bool:
        return _direction(self.learned_effect) == _direction(self.truth_effect)

    def to_dict(self) -> dict[str, object]:
        d = asdict(self)
        d.update(
            truth_effect=self.truth_effect,
            learned_effect=self.learned_effect,
            abs_error_do=self.abs_error_do,
            abs_error_effect=self.abs_error_effect,
            direction_correct=self.direction_correct,
        )
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()}


def _direction(effect: float) -> int:
    return 0 if abs(effect) < NO_EFFECT else int(np.sign(effect))


@dataclass(frozen=True)
class ComparisonSummary:
    n_cases: int
    mae_p_observed: float
    mae_p_do: float
    mae_effect: float
    direction_accuracy: float
    mae_latency_ms: float
    cases: tuple[CaseResult, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "n_cases": self.n_cases,
            "mae_p_observed": round(self.mae_p_observed, 4),
            "mae_p_do": round(self.mae_p_do, 4),
            "mae_effect": round(self.mae_effect, 4),
            "direction_accuracy": round(self.direction_accuracy, 4),
            "mae_latency_ms": round(self.mae_latency_ms, 2),
            "cases": [c.to_dict() for c in self.cases],
        }


def compare_case(
    model: StructuralModel,
    scenario: str,
    interventions: dict[str, float],
    seed: int | None = None,
    n_runs: int = 50,
    window: tuple[int, int] | None = None,
) -> CaseResult:
    """Learned vs. true ``P(outage)`` (observed and under ``do()``) on one scenario."""
    from causaltwin.simulator import Intervention as SimIntervention
    from causaltwin.simulator import get_scenario, simulate

    seed = model.seed if seed is None else seed
    sc = get_scenario(scenario)
    win = window or sc.incident_window or (0, sc.n_steps)

    truth_obs = simulate(sc, seed, n_runs)
    sim_ivs = [SimIntervention(k, v) for k, v in interventions.items()]
    truth_do = simulate(sc, seed, n_runs, sim_ivs)

    context = from_simulation(truth_obs, run=0)
    start = max(model.max_lag, win[0] - WARMUP)
    obs, intv = model.do(context, interventions, start, win[1], n_runs, seed)

    lat = "api_latency_ms"
    if lat in model.variables:
        learned_lat = intv.mean_trajectory(lat, win)
        true_lat = truth_do.data[lat][:, win[0] : win[1]].mean(axis=0)
        latency_mae = float(np.mean(np.abs(learned_lat - true_lat)))
    else:
        latency_mae = float("nan")

    return CaseResult(
        scenario=scenario,
        interventions=dict(interventions),
        window=(int(win[0]), int(win[1])),
        truth_p_observed=truth_obs.outage_probability(win),
        truth_p_do=truth_do.outage_probability(win),
        learned_p_observed=obs.outage_probability(win),
        learned_p_do=intv.outage_probability(win),
        latency_mae=latency_mae,
    )


def compare_to_truth(
    model: StructuralModel,
    cases: tuple[tuple[str, dict[str, float]], ...] = DEFAULT_CASES,
    seed: int | None = None,
    n_runs: int = 50,
) -> ComparisonSummary:
    results = tuple(compare_case(model, sc, iv, seed, n_runs) for sc, iv in cases)
    return ComparisonSummary(
        n_cases=len(results),
        mae_p_observed=float(
            np.mean([abs(r.learned_p_observed - r.truth_p_observed) for r in results])
        ),
        mae_p_do=float(np.mean([r.abs_error_do for r in results])),
        mae_effect=float(np.mean([r.abs_error_effect for r in results])),
        direction_accuracy=float(np.mean([r.direction_correct for r in results])),
        mae_latency_ms=float(np.nanmean([r.latency_mae for r in results])),
        cases=results,
    )
