"""Minimal-intervention optimizer on the learned structural model (methodology 4.2)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from causaltwin.ingest import CausalFrame
from causaltwin.model import Intervention, StructuralModel
from causaltwin.recommend.levers import DEFAULT_LEVERS, Lever

DEFAULT_TARGET = 0.05
WARMUP = 60


@dataclass(frozen=True)
class Candidate:
    """A (possibly multi-lever) intervention with its predicted risk and cost."""

    settings: tuple[tuple[str, float], ...]  # (variable, value)
    actions: tuple[str, ...]
    magnitude: float
    cost: float
    risk: float

    @property
    def variables(self) -> tuple[str, ...]:
        return tuple(v for v, _ in self.settings)

    def interventions(self, window: tuple[int, int]) -> list[Intervention]:
        return [Intervention(v, x, window[0], window[1]) for v, x in self.settings]

    def to_dict(self) -> dict[str, object]:
        return {
            "settings": [{"variable": v, "value": round(x, 4)} for v, x in self.settings],
            "actions": list(self.actions),
            "magnitude": round(self.magnitude, 4),
            "cost": round(self.cost, 4),
            "risk": round(self.risk, 4),
        }


@dataclass(frozen=True)
class Recommendation:
    method: str
    window: tuple[int, int]
    target: float
    risk_before: float
    best: Candidate | None
    meets_target: bool
    alternatives: tuple[Candidate, ...] = field(default_factory=tuple)
    details: dict[str, object] = field(default_factory=dict)

    @property
    def risk_after(self) -> float:
        return self.best.risk if self.best else self.risk_before

    def interventions(self) -> list[Intervention]:
        return self.best.interventions(self.window) if self.best else []

    def to_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "window": list(self.window),
            "target": self.target,
            "risk_before": round(self.risk_before, 4),
            "risk_after": round(self.risk_after, 4),
            "meets_target": self.meets_target,
            "recommendation": self.best.to_dict() if self.best else None,
            "alternatives": [c.to_dict() for c in self.alternatives],
            "details": self.details,
        }


def _context_df(context: CausalFrame | pd.DataFrame) -> pd.DataFrame:
    return context.data if isinstance(context, CausalFrame) else context


def current_levels(
    context: CausalFrame | pd.DataFrame, window: tuple[int, int], levers: Sequence[Lever]
) -> dict[str, float]:
    """Mean of each lever's variable over ``window`` in the context (where the incident put it)."""
    df = _context_df(context)
    seg = df.iloc[window[0] : window[1]]
    return {lv.variable: float(seg[lv.variable].mean()) for lv in levers if lv.variable in df}


def make_candidate(
    settings: Sequence[tuple[Lever, float]], current: dict[str, float], risk: float
) -> Candidate:
    return Candidate(
        settings=tuple((lv.variable, float(x)) for lv, x in settings),
        actions=tuple(lv.describe(x) for lv, x in settings),
        magnitude=float(sum(lv.magnitude(x, current[lv.variable]) for lv, x in settings)),
        cost=float(sum(lv.cost(x, current[lv.variable]) for lv, x in settings)),
        risk=float(risk),
    )


def recommend(
    model: StructuralModel,
    context: CausalFrame | pd.DataFrame,
    window: tuple[int, int],
    target: float = DEFAULT_TARGET,
    levers: Sequence[Lever] = DEFAULT_LEVERS,
    n_runs: int = 20,
    seed: int | None = None,
    grid_size: int = 6,
    refine_steps: int = 3,
    warmup: int = WARMUP,
) -> Recommendation:
    """Cheapest intervention whose predicted ``P(outage)`` over ``window`` is <= ``target``."""
    if model.outcome is None:
        raise ValueError("Model has no outcome variable")
    seed = model.seed if seed is None else seed
    levers = [lv for lv in levers if lv.variable in model.variables]
    current = current_levels(context, window, levers)
    start = max(model.max_lag, window[0] - warmup)

    def evaluate(settings_list: list[list[tuple[Lever, float]]]) -> list[float]:
        specs = [
            [Intervention(lv.variable, x, window[0], window[1]) for lv, x in st]
            for st in settings_list
        ]
        results = model.rollout_many(context, specs, start, window[1], n_runs, seed)
        return [r.outage_probability(window) for r in results]

    risk_before = evaluate([[]])[0]

    grid = [[(lv, x)] for lv in levers for x in lv.grid(grid_size)]
    risks = evaluate(grid)
    evaluated: dict[tuple, Candidate] = {}
    for st, r in zip(grid, risks, strict=True):
        cand = make_candidate(st, current, r)
        evaluated[cand.settings] = cand

    # Bisection towards the gentlest passing setting of each continuous lever.
    for lv in levers:
        if lv.kind != "continuous":
            continue
        points = sorted(
            (c for c in evaluated.values() if c.variables == (lv.variable,)),
            key=lambda c: lv.magnitude(c.settings[0][1], current[lv.variable]),
        )
        passing = [c for c in points if c.risk <= target]
        if not passing:
            continue
        good = passing[0].settings[0][1]
        failing = [
            c
            for c in points
            if c.risk > target
            and lv.magnitude(c.settings[0][1], current[lv.variable])
            < lv.magnitude(good, current[lv.variable])
        ]
        bad = failing[-1].settings[0][1] if failing else lv.clip(current[lv.variable])
        for _ in range(refine_steps):
            mid = (good + bad) / 2
            r = evaluate([[(lv, mid)]])[0]
            cand = make_candidate([(lv, mid)], current, r)
            evaluated[cand.settings] = cand
            if r <= target:
                good = mid
            else:
                bad = mid

    singles = list(evaluated.values())
    combos_tried = False
    if not any(c.risk <= target for c in singles):
        # Fallback: the two most risk-reducing levers together (their best settings).
        best_per_lever: dict[str, Candidate] = {}
        for c in singles:
            v = c.variables[0]
            if v not in best_per_lever or (c.risk, c.cost) < (
                best_per_lever[v].risk,
                best_per_lever[v].cost,
            ):
                best_per_lever[v] = c
        top = sorted(best_per_lever.values(), key=lambda c: (c.risk, c.cost))[:2]
        if len(top) == 2:
            combos_tried = True
            by_name = {lv.variable: lv for lv in levers}
            st = [(by_name[c.variables[0]], c.settings[0][1]) for c in top]
            r = evaluate([st])[0]
            cand = make_candidate(st, current, r)
            evaluated[cand.settings] = cand

    candidates = list(evaluated.values())
    passing = [c for c in candidates if c.risk <= target]
    if passing:
        best = min(passing, key=lambda c: (c.cost, c.risk))
        meets = True
    else:
        best = min(candidates, key=lambda c: (c.risk, c.cost))
        meets = False
    alternatives = tuple(
        sorted(
            (c for c in candidates if c is not best),
            key=lambda c: (c.risk > target, c.cost if c.risk <= target else c.risk),
        )
    )
    return Recommendation(
        method="causal",
        window=(int(window[0]), int(window[1])),
        target=target,
        risk_before=risk_before,
        best=best,
        meets_target=meets,
        alternatives=alternatives,
        details={
            "n_candidates": len(candidates),
            "n_runs": n_runs,
            "seed": seed,
            "combination_tried": combos_tried,
            "current_levels": {k: round(v, 4) for k, v in current.items()},
            "risk_reduction": round(float(np.clip(risk_before - best.risk, -1, 1)), 4),
        },
    )
