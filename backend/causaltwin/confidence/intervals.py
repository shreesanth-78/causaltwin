"""Uncertainty intervals for ``do()`` effects (methodology 5.2).

Epistemic spread comes from an ensemble of structural models fitted on random contiguous
subsamples of the training history; aleatoric spread from the Monte-Carlo runs.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from causaltwin.discovery.graph import DiscoveredGraph
from causaltwin.ingest import CausalFrame
from causaltwin.model import StructuralModel
from causaltwin.model.structural import InterventionSpec, as_interventions

Z = {0.8: 1.2816, 0.9: 1.6449, 0.95: 1.96, 0.99: 2.5758}


@dataclass
class ModelEnsemble:
    members: list[StructuralModel]
    subsamples: list[tuple[int, int]]

    @classmethod
    def fit(
        cls,
        frame: CausalFrame,
        graph: DiscoveredGraph | Iterable[tuple[str, str, int]],
        k: int = 5,
        fraction: float = 0.8,
        regressor: str = "gbm_linear",
        seed: int | None = None,
        graphs: Sequence[DiscoveredGraph] | None = None,
    ) -> ModelEnsemble:
        """Fit ``k`` members on random contiguous subsamples.

        With ``graphs`` (e.g. the bootstrap graphs of :func:`bootstrap_stability`), member
        ``i`` uses ``graphs[i % len(graphs)]`` instead of ``graph``, so the interval also
        reflects uncertainty in the graph structure, not only in the fitted equations.
        """
        from causaltwin.confidence.stability import subsample_windows

        if seed is None:
            from causaltwin.config import get_settings

            seed = get_settings().random_seed
        if k < 2:
            raise ValueError("An ensemble needs at least 2 members")
        if graphs is not None and not graphs:
            raise ValueError("graphs must not be empty")
        graph = graph if isinstance(graph, DiscoveredGraph) else list(graph)
        windows = subsample_windows(len(frame), k, fraction, seed)
        members = [
            StructuralModel.fit(
                frame.slice(a, b),
                graphs[i % len(graphs)] if graphs else graph,
                regressor,
                seed=seed + i,
            )
            for i, (a, b) in enumerate(windows)
        ]
        return cls(members, windows)


@dataclass(frozen=True)
class EffectInterval:
    level: float
    window: tuple[int, int]
    p_observed: float
    p_do: float
    p_do_lower: float
    p_do_upper: float
    effect: float  # point estimate (full model): P(outage) - P(outage | do)
    lower: float
    upper: float
    member_effects: tuple[float, ...]
    mc_se: float

    @property
    def significant(self) -> bool:
        """True when the interval excludes zero."""
        return self.lower > 0 or self.upper < 0

    def contains(self, value: float) -> bool:
        return self.lower <= value <= self.upper

    def to_dict(self) -> dict[str, object]:
        return {
            "level": self.level,
            "window": list(self.window),
            "p_observed": round(self.p_observed, 4),
            "p_do": round(self.p_do, 4),
            "p_do_interval": [round(self.p_do_lower, 4), round(self.p_do_upper, 4)],
            "effect": round(self.effect, 4),
            "effect_interval": [round(self.lower, 4), round(self.upper, 4)],
            "significant": self.significant,
            "member_effects": [round(e, 4) for e in self.member_effects],
            "mc_se": round(self.mc_se, 5),
        }


def _paired(
    model: StructuralModel,
    context: CausalFrame | pd.DataFrame,
    ivs: Sequence,
    start: int,
    end: int,
    window: tuple[int, int],
    n_runs: int,
    seed: int,
) -> tuple[float, float, np.ndarray]:
    obs, intv = model.rollout_many(context, [(), ivs], start, end, n_runs, seed)
    a, b = window
    per_run_obs = obs.series(obs.outcome)[:, a:b].mean(axis=1)
    per_run_do = intv.series(intv.outcome)[:, a:b].mean(axis=1)
    return float(per_run_obs.mean()), float(per_run_do.mean()), per_run_obs - per_run_do


def effect_interval(
    model: StructuralModel,
    ensemble: ModelEnsemble,
    context: CausalFrame | pd.DataFrame,
    interventions: InterventionSpec,
    window: tuple[int, int],
    start: int | None = None,
    n_runs: int = 30,
    seed: int | None = None,
    level: float = 0.95,
) -> EffectInterval:
    """Point effect from ``model`` with an interval from the ensemble spread + MC error."""
    if level not in Z:
        raise ValueError(f"level must be one of {sorted(Z)}")
    if model.outcome is None:
        raise ValueError("Model has no outcome variable")
    seed = model.seed if seed is None else seed
    ivs = as_interventions(interventions)
    start = max(model.max_lag, window[0] if start is None else start)
    end = window[1]

    p_obs, p_do, diffs = _paired(model, context, ivs, start, end, window, n_runs, seed)
    mc_se = float(diffs.std(ddof=1) / np.sqrt(len(diffs))) if len(diffs) > 1 else 0.0
    member = [_paired(m, context, ivs, start, end, window, n_runs, seed) for m in ensemble.members]
    effects = np.array([o - d for o, d, _ in member])
    p_dos = np.array([d for _, d, _ in member])

    # Centred on the full model's estimate; the ensemble only sets the width.
    q = Z[level]
    half = q * float(np.sqrt(effects.var(ddof=1) + mc_se**2))
    centre = p_obs - p_do
    half_p = q * float(np.sqrt(p_dos.var(ddof=1) + mc_se**2))
    return EffectInterval(
        level=level,
        window=(int(window[0]), int(window[1])),
        p_observed=p_obs,
        p_do=p_do,
        p_do_lower=float(np.clip(p_do - half_p, 0, 1)),
        p_do_upper=float(np.clip(p_do + half_p, 0, 1)),
        effect=p_obs - p_do,
        lower=float(np.clip(centre - half, -1, 1)),
        upper=float(np.clip(centre + half, -1, 1)),
        member_effects=tuple(float(e) for e in effects),
        mc_se=mc_se,
    )
