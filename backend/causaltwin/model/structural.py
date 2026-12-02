"""Learned structural causal model: per-node equations and forward ``do()`` rollouts.

See ``docs/methodology.md`` sections 3.1 and 3.2.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import networkx as nx
import numpy as np
import pandas as pd

from causaltwin.discovery.graph import DiscoveredGraph, Link
from causaltwin.ingest import CausalFrame
from causaltwin.model.regressors import (
    REGRESSORS,
    ConstantProbability,
    make_classifier,
    make_regressor,
)


@dataclass(frozen=True)
class Intervention:
    """``do(variable = value)`` on the step window ``[start, end)`` (``None`` = open)."""

    variable: str
    value: float
    start: int | None = None
    end: int | None = None

    def active(self, t: int) -> bool:
        return (self.start is None or t >= self.start) and (self.end is None or t < self.end)


InterventionSpec = Mapping[str, float] | Sequence[Intervention]


def as_interventions(spec: InterventionSpec) -> tuple[Intervention, ...]:
    if isinstance(spec, Mapping):
        return tuple(Intervention(k, float(v)) for k, v in spec.items())
    return tuple(spec)


@dataclass
class NodeModel:
    name: str
    parents: tuple[tuple[str, int], ...]
    estimator: object
    is_outcome: bool
    lower: float
    upper: float
    residuals: np.ndarray
    score: float  # R^2 for metrics, AUC for the outcome (nan if undefined)
    score_name: str

    def predict(self, features: np.ndarray) -> np.ndarray:
        if self.is_outcome:
            return self.estimator.predict_proba(features)[:, 1]
        return self.estimator.predict(features)

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "parents": [{"source": p, "lag": lag} for p, lag in self.parents],
            "kind": "outcome" if self.is_outcome else "metric",
            "score_name": self.score_name,
            "score": None if np.isnan(self.score) else round(float(self.score), 4),
            "bounds": [self.lower, self.upper],
            "residual_std": round(float(np.std(self.residuals)), 6),
        }


@dataclass
class RolloutResult:
    variables: tuple[str, ...]
    start: int
    end: int
    values: np.ndarray  # (n_runs, n_steps, n_vars); outcome column holds P(outage)
    outcome: str | None
    interventions: tuple[Intervention, ...] = field(default_factory=tuple)

    def series(self, name: str) -> np.ndarray:
        return self.values[:, :, self.variables.index(name)]

    def mean_trajectory(self, name: str, window: tuple[int, int] | None = None) -> np.ndarray:
        a, b = window or (self.start, self.end)
        return self.series(name)[:, a:b].mean(axis=0)

    def outage_probability(self, window: tuple[int, int] | None = None) -> float:
        if self.outcome is None:
            raise ValueError("Model has no outcome variable")
        a, b = window or (self.start, self.end)
        return float(self.series(self.outcome)[:, a:b].mean())


class StructuralModel:
    """Per-node structural equations fitted on a frame using a discovered graph."""

    def __init__(
        self,
        nodes: dict[str, NodeModel],
        variables: tuple[str, ...],
        roles: dict[str, str],
        order: list[str],
        max_lag: int,
        regressor: str,
        dropped_links: list[Link],
        seed: int,
    ) -> None:
        self.nodes = nodes
        self.variables = variables
        self.roles = roles
        self.order = order
        self.max_lag = max_lag
        self.regressor = regressor
        self.dropped_links = dropped_links
        self.seed = seed
        self.pruned_links: list[Link] = []

    # --- construction -------------------------------------------------------------------

    @classmethod
    def fit(
        cls,
        frame: CausalFrame,
        graph: DiscoveredGraph | Iterable[tuple[str, str, int]],
        regressor: str = "gbm_linear",
        seed: int | None = None,
        refine_parents: bool = True,
        refine_tol: float = 0.02,
    ) -> StructuralModel:
        """Fit one equation per non-event variable with its discovered parents.

        ``graph`` is a :class:`DiscoveredGraph` or ``(parent, child, lag)`` triples (e.g. the
        ground truth, for an oracle comparison). With ``refine_parents``, each node's parent
        set is checked for unexplained self-lags on a held-out time split (methodology 3.1).
        """
        if regressor not in REGRESSORS:
            raise ValueError(f"Unknown regressor {regressor!r}; expected one of {REGRESSORS}")
        if seed is None:
            from causaltwin.config import get_settings

            seed = get_settings().random_seed
        roles = dict(frame.roles)
        variables = frame.columns
        links = _directed_links(graph, set(variables), roles)
        links, dropped = _break_contemporaneous_cycles(links)
        parents: dict[str, list[tuple[str, int]]] = {v: [] for v in variables}
        for lk in links:
            parents[lk.target].append((lk.source, lk.lag))
        max_lag = max([lag for lk in links for lag in [lk.lag]] + [1])

        data = frame.data[list(variables)].to_numpy(float)
        col = {v: i for i, v in enumerate(variables)}
        n = len(data)
        nodes: dict[str, NodeModel] = {}
        pruned: list[Link] = []
        for name in variables:
            if roles[name] == "event" or not parents[name]:
                continue
            ps = tuple(sorted(set(parents[name]), key=lambda p: (p[1], p[0])))
            is_outcome = roles[name] == "outcome"
            y = data[max_lag:, col[name]]

            def design(cols: tuple[tuple[str, int], ...]) -> np.ndarray:
                return np.column_stack([data[max_lag - lag : n - lag, col[p]] for p, lag in cols])

            if refine_parents and len(ps) > 1:
                ps, removed = _refine_parents(
                    ps, name, design, y, is_outcome, regressor, seed, refine_tol
                )
                pruned.extend(Link(p, name, lag) for p, lag in removed)
            nodes[name] = _fit_node(name, ps, design(ps), y, is_outcome, regressor, seed)

        kept = {(p, name, lag) for name, node in nodes.items() for p, lag in node.parents}
        contemp = nx.DiGraph()
        contemp.add_nodes_from(variables)
        contemp.add_edges_from((p, c) for p, c, lag in kept if lag == 0)
        rank = {v: i for i, v in enumerate(variables)}
        order = list(nx.lexicographical_topological_sort(contemp, key=lambda v: rank[v]))
        model = cls(nodes, variables, roles, order, max_lag, regressor, dropped, seed)
        model.pruned_links = pruned
        return model

    # --- inspection ---------------------------------------------------------------------

    @property
    def outcome(self) -> str | None:
        return next((v for v, r in self.roles.items() if r == "outcome"), None)

    @property
    def exogenous(self) -> tuple[str, ...]:
        return tuple(v for v in self.variables if v not in self.nodes)

    def parents(self, name: str) -> tuple[tuple[str, int], ...]:
        return self.nodes[name].parents if name in self.nodes else ()

    def summary(self) -> dict[str, object]:
        return {
            "regressor": self.regressor,
            "seed": self.seed,
            "max_lag": self.max_lag,
            "order": self.order,
            "exogenous": list(self.exogenous),
            "outcome": self.outcome,
            "nodes": [self.nodes[v].to_dict() for v in self.order if v in self.nodes],
            "dropped_links": [lk.to_dict() for lk in self.dropped_links],
            "pruned_links": [
                {"source": lk.source, "target": lk.target, "lag": lk.lag}
                for lk in self.pruned_links
            ],
        }

    # --- simulation ---------------------------------------------------------------------

    def rollout(
        self,
        context: CausalFrame | pd.DataFrame,
        interventions: InterventionSpec = (),
        start: int | None = None,
        end: int | None = None,
        n_runs: int = 50,
        seed: int | None = None,
    ) -> RolloutResult:
        """Simulate forward from ``start`` to ``end`` (positional steps of ``context``)."""
        return self.rollout_many(context, [interventions], start, end, n_runs, seed)[0]

    def rollout_many(
        self,
        context: CausalFrame | pd.DataFrame,
        candidates: Sequence[InterventionSpec],
        start: int | None = None,
        end: int | None = None,
        n_runs: int = 50,
        seed: int | None = None,
    ) -> list[RolloutResult]:
        """Roll out several intervention sets in one batch.

        Candidates and runs share one array axis; every candidate reuses the same residual
        draws as a single :meth:`rollout` with ``seed`` (common random numbers).
        """
        ctx = context.data if isinstance(context, CausalFrame) else context
        missing = [v for v in self.variables if v not in ctx.columns]
        if missing:
            raise ValueError(f"Context is missing columns: {missing}")
        specs = [as_interventions(c) for c in candidates]
        if not specs:
            return []
        unknown = sorted({iv.variable for ivs in specs for iv in ivs} - set(self.variables))
        if unknown:
            raise KeyError(f"Unknown variable(s): {unknown}")
        if n_runs < 1:
            raise ValueError("n_runs must be >= 1")

        base = ctx[list(self.variables)].to_numpy(float)
        n_steps = len(base)
        start = self.max_lag if start is None else max(start, self.max_lag)
        end = n_steps if end is None else min(end, n_steps)
        if start >= end:
            raise ValueError("Empty rollout window")
        seed = self.seed if seed is None else seed

        n_specs = len(specs)
        lanes = n_specs * n_runs
        col = {v: i for i, v in enumerate(self.variables)}
        vals = np.repeat(base[None, :, :], lanes, axis=0)
        # Residual draws are fixed up front (independent of interventions), so rollouts
        # with the same seed share their noise whatever is intervened on.
        rng = np.random.default_rng(seed)
        noise_idx = {
            name: np.tile(rng.integers(0, len(node.residuals), size=(end - start, n_runs)), n_specs)
            for name, node in sorted(self.nodes.items())
            if not node.is_outcome
        }
        # variable -> [(lane slice, interventions on that variable)]
        by_var: dict[str, list[tuple[slice, list[Intervention]]]] = {}
        for k, ivs in enumerate(specs):
            lane = slice(k * n_runs, (k + 1) * n_runs)
            per: dict[str, list[Intervention]] = {}
            for iv in ivs:
                per.setdefault(iv.variable, []).append(iv)
            for name, items in per.items():
                by_var.setdefault(name, []).append((lane, items))

        def apply(name: str, t: int) -> None:
            for lane, items in by_var.get(name, ()):
                active = [iv for iv in items if iv.active(t)]
                if active:
                    vals[lane, t, col[name]] = active[-1].value

        # Interventions that start before the rollout still shape the lag history.
        for name in by_var:
            for t in range(start):
                apply(name, t)

        for t in range(start, end):
            for name in self.order:
                node = self.nodes.get(name)
                if node is not None:
                    feats = np.column_stack([vals[:, t - lag, col[p]] for p, lag in node.parents])
                    pred = node.predict(feats)
                    if not node.is_outcome:
                        noise = node.residuals[noise_idx[name][t - start]]
                        pred = np.clip(pred + noise, node.lower, node.upper)
                    vals[:, t, col[name]] = pred
                apply(name, t)  # forced values win (exogenous nodes keep the context)

        return [
            RolloutResult(
                self.variables, start, end, vals[k * n_runs : (k + 1) * n_runs], self.outcome, ivs
            )
            for k, ivs in enumerate(specs)
        ]

    def do(
        self,
        context: CausalFrame | pd.DataFrame,
        interventions: InterventionSpec,
        start: int | None = None,
        end: int | None = None,
        n_runs: int = 50,
        seed: int | None = None,
    ) -> tuple[RolloutResult, RolloutResult]:
        """Observational and intervened rollouts sharing context and residual draws."""
        obs = self.rollout(context, (), start, end, n_runs, seed)
        intv = self.rollout(context, interventions, start, end, n_runs, seed)
        return obs, intv


# --- helpers ----------------------------------------------------------------------------


def _directed_links(
    graph: DiscoveredGraph | Iterable[tuple[str, str, int]],
    variables: set[str],
    roles: Mapping[str, str],
) -> list[Link]:
    if isinstance(graph, DiscoveredGraph):
        links = [lk for lk in graph.links if lk.kind == "directed"]
    else:
        links = [Link(p, c, lag) for p, c, lag in graph]
    out = []
    for lk in links:
        if lk.source not in variables or lk.target not in variables:
            continue
        if roles.get(lk.target) == "event":
            continue
        if lk.source == lk.target and (lk.lag == 0 or roles.get(lk.target) == "outcome"):
            continue  # the outcome is a per-step SLO rule on metrics, not autoregressive
        out.append(lk)
    return out


def _break_contemporaneous_cycles(links: list[Link]) -> tuple[list[Link], list[Link]]:
    links = list(links)
    dropped: list[Link] = []
    while True:
        g = nx.DiGraph()
        g.add_edges_from((lk.source, lk.target) for lk in links if lk.lag == 0)
        try:
            cycle = nx.find_cycle(g)
        except nx.NetworkXNoCycle:
            return links, dropped
        edges = set(cycle)
        candidates = [lk for lk in links if lk.lag == 0 and (lk.source, lk.target) in edges]
        weakest = min(candidates, key=lambda lk: (lk.support, abs(lk.strength)))
        links.remove(weakest)
        dropped.append(weakest)


def _validation_score(
    x: np.ndarray, y: np.ndarray, is_outcome: bool, regressor: str, seed: int
) -> float:
    """Held-out skill on the last 25 % of the series (time-ordered split).

    R^2 for metrics; Brier skill score for the outcome.
    """
    split = int(len(y) * 0.75)
    xtr, xva, ytr, yva = x[:split], x[split:], y[:split], y[split:]
    if is_outcome:
        labels_tr, labels_va = (ytr > 0.5).astype(int), (yva > 0.5).astype(int)
        if labels_tr.min() == labels_tr.max():
            return 0.0
        p = make_classifier(regressor, seed).fit(xtr, labels_tr).predict_proba(xva)[:, 1]
        base = np.mean((labels_va - labels_tr.mean()) ** 2)
        return 1.0 - float(np.mean((labels_va - p) ** 2)) / base if base > 0 else 0.0
    pred = make_regressor(regressor, seed).fit(xtr, ytr).predict(xva)
    var = float(np.var(yva))
    return 1.0 - float(np.mean((yva - pred) ** 2)) / var if var > 0 else 0.0


def _refine_parents(
    parents: tuple[tuple[str, int], ...],
    name: str,
    design,
    y: np.ndarray,
    is_outcome: bool,
    regressor: str,
    seed: int,
    tol: float,
) -> tuple[tuple[tuple[str, int], ...], list[tuple[str, int]]]:
    """Drop ``name``'s own lags if its cross-variable parents alone reach held-out skill
    within ``tol`` of the full parent set.

    Only self-lags are tested: under one-step prediction a variable's own past nearly
    always looks useful, so the check asks whether that persistence is already explained
    by the parents (as when ``gc_pause_ms`` inherits the persistence of ``memory_util``).
    """
    own = [p for p in parents if p[0] == name]
    cross = tuple(p for p in parents if p[0] != name)
    if not own or not cross:
        return parents, []
    full = _validation_score(design(parents), y, is_outcome, regressor, seed)
    without = _validation_score(design(cross), y, is_outcome, regressor, seed)
    if without >= full - tol:
        return cross, own
    return parents, []


def _fit_node(
    name: str,
    parents: tuple[tuple[str, int], ...],
    x: np.ndarray,
    y: np.ndarray,
    is_outcome: bool,
    regressor: str,
    seed: int,
) -> NodeModel:
    if is_outcome:
        labels = (y > 0.5).astype(int)
        if labels.min() == labels.max():
            est = ConstantProbability(float(labels.mean()))
            score = float("nan")
        else:
            est = make_classifier(regressor, seed).fit(x, labels)
            from sklearn.metrics import roc_auc_score

            score = float(roc_auc_score(labels, est.predict_proba(x)[:, 1]))
        return NodeModel(name, parents, est, True, 0.0, 1.0, np.zeros(1), score, "auc")

    est = make_regressor(regressor, seed).fit(x, y)
    fitted = est.predict(x)
    resid = y - fitted
    var = float(np.var(y))
    score = 1.0 - float(np.var(resid)) / var if var > 0 else float("nan")
    return NodeModel(name, parents, est, False, float(y.min()), float(y.max()), resid, score, "r2")
