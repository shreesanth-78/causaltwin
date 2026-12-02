"""DoWhy refutation diagnostics for discovered edges (methodology 5.3)."""

from __future__ import annotations

import logging
import warnings
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from causaltwin.discovery.graph import DiscoveredGraph
from causaltwin.ingest import CausalFrame

MIN_ROWS = 50
ZERO_EFFECT = 0.02  # |estimate| below this (in sd units) cannot be refuted meaningfully
SIGNIFICANCE = 0.05  # an estimate that is not significant has no effect to refute

# name -> (DoWhy method, kwargs, relative tolerance, compare-to: "zero" or "estimate")
REFUTERS: dict[str, tuple[str, dict, float, str]] = {
    "placebo_treatment": ("placebo_treatment_refuter", {"placebo_type": "permute"}, 0.1, "zero"),
    "random_common_cause": ("random_common_cause", {}, 0.1, "estimate"),
    "data_subset": ("data_subset_refuter", {"subset_fraction": 0.8}, 0.2, "estimate"),
}


@dataclass(frozen=True)
class RefutationTest:
    name: str
    new_effect: float | None
    p_value: float | None
    passed: bool | None  # None = could not run
    note: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "new_effect": None if self.new_effect is None else round(self.new_effect, 5),
            "p_value": None if self.p_value is None else round(self.p_value, 4),
            "passed": self.passed,
            "note": self.note,
        }


@dataclass(frozen=True)
class EdgeRefutation:
    source: str
    target: str
    lag: int
    estimate: float | None
    common_causes: tuple[str, ...]
    n_rows: int
    verdict: str  # robust | fragile | inconclusive
    reason: str = ""
    tests: tuple[RefutationTest, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "target": self.target,
            "lag": self.lag,
            "estimate": None if self.estimate is None else round(self.estimate, 5),
            "common_causes": list(self.common_causes),
            "n_rows": self.n_rows,
            "verdict": self.verdict,
            "reason": self.reason,
            "tests": [t.to_dict() for t in self.tests],
        }


def _col(name: str, lag: int) -> str:
    return f"{name}__lag{lag}"


def _parents(graph: DiscoveredGraph, node: str) -> list[tuple[str, int]]:
    return sorted(
        {(lk.source, lk.lag) for lk in graph.links if lk.target == node and lk.kind == "directed"}
    )


def edge_dataset(
    frame: CausalFrame | pd.DataFrame,
    graph: DiscoveredGraph,
    source: str,
    target: str,
    lag: int,
) -> tuple[pd.DataFrame, list[str]]:
    """Rows t with treatment ``source[t-lag]``, outcome ``target[t]`` and aligned confounders.

    Common causes: the other parents of ``target``, the parents of ``source`` (relative to the
    treatment time) and ``target[t-1]``; all z-scored, constant columns dropped.
    """
    data = frame.data if isinstance(frame, CausalFrame) else frame
    if source not in data or target not in data:
        raise KeyError("Edge variables must be columns of the frame")
    # (variable, total lag relative to t)
    adj: set[tuple[str, int]] = {(target, 1)}
    adj |= {(p, lg) for p, lg in _parents(graph, target) if (p, lg) != (source, lag)}
    adj |= {(q, lag + m) for q, m in _parents(graph, source)}
    adj.discard((source, lag))
    adj.discard((target, 0))
    max_lag = max([lag] + [lg for _, lg in adj])
    n = len(data)
    rows = n - max_lag
    cols = {
        "treatment": data[source].to_numpy(float)[max_lag - lag : n - lag],
        "outcome": data[target].to_numpy(float)[max_lag:],
    }
    for v, lg in sorted(adj):
        if v in data:
            cols[_col(v, lg)] = data[v].to_numpy(float)[max_lag - lg : n - lg]
    df = pd.DataFrame(cols, index=range(rows))
    std = df.std(ddof=0)
    keep = [c for c in df.columns if c in ("treatment", "outcome") or std[c] > 1e-12]
    df = df[keep]
    for c in df.columns:
        if std[c] > 1e-12:
            df[c] = (df[c] - df[c].mean()) / std[c]
    common = [c for c in df.columns if c not in ("treatment", "outcome")]
    return df, common


def refute_edge(
    frame: CausalFrame | pd.DataFrame,
    graph: DiscoveredGraph,
    source: str,
    target: str,
    lag: int = 0,
    seed: int | None = None,
    num_simulations: int = 20,
) -> EdgeRefutation:
    """Estimate ``source[t-lag] -> target[t]`` with DoWhy and run the refuters."""
    if seed is None:
        from causaltwin.config import get_settings

        seed = get_settings().random_seed

    def inconclusive(reason: str, est=None, common=(), n=0, tests=()) -> EdgeRefutation:
        return EdgeRefutation(
            source, target, lag, est, tuple(common), n, "inconclusive", reason, tuple(tests)
        )

    try:
        df, common = edge_dataset(frame, graph, source, target, lag)
    except KeyError as exc:
        return inconclusive(str(exc))
    if len(df) < MIN_ROWS:
        return inconclusive(f"only {len(df)} rows (< {MIN_ROWS})", n=len(df))
    if df["treatment"].std(ddof=0) <= 1e-12:
        return inconclusive("treatment is constant in this data", common=common, n=len(df))
    if df["outcome"].std(ddof=0) <= 1e-12:
        return inconclusive("outcome is constant in this data", common=common, n=len(df))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        logging.getLogger("dowhy").setLevel(logging.ERROR)
        try:
            from dowhy import CausalModel

            model = CausalModel(
                data=df,
                treatment="treatment",
                outcome="outcome",
                common_causes=common or None,
            )
            estimand = model.identify_effect(proceed_when_unidentifiable=True)
            estimate = model.estimate_effect(
                estimand, method_name="backdoor.linear_regression", test_significance=True
            )
            est = float(estimate.value)
            p_est = float(np.ravel(estimate.test_stat_significance()["p_value"])[0])
        except Exception as exc:  # noqa: BLE001 - any DoWhy failure is reported, not raised
            return inconclusive(f"estimation failed: {exc}", common=common, n=len(df))
        if not np.isfinite(est):
            return inconclusive("non-finite estimate", common=common, n=len(df))
        if abs(est) < ZERO_EFFECT or not p_est < SIGNIFICANCE:
            return inconclusive(
                f"no detectable effect to refute (estimate {est:.4f} sd, p = {p_est:.3g})",
                est,
                common,
                len(df),
            )

        tests: list[RefutationTest] = []
        for name, (method, kwargs, tol, against) in REFUTERS.items():
            try:
                res = model.refute_estimate(
                    estimand,
                    estimate,
                    method_name=method,
                    random_seed=seed,
                    num_simulations=num_simulations,
                    **kwargs,
                )
                new = float(res.new_effect)
                p = (res.refutation_result or {}).get("p_value")
                p = None if p is None else float(p)
                bound = tol * abs(est) + ZERO_EFFECT
                gap = abs(new) if against == "zero" else abs(new - est)
                tests.append(RefutationTest(name, new, p, bool(gap <= bound)))
            except Exception as exc:  # noqa: BLE001
                tests.append(RefutationTest(name, None, None, None, f"refuter failed: {exc}"))

    if any(t.passed is None for t in tests):
        return inconclusive("a refuter could not run", est, common, len(df), tests)
    verdict = "robust" if all(t.passed for t in tests) else "fragile"
    failed = [t.name for t in tests if not t.passed]
    return EdgeRefutation(
        source,
        target,
        lag,
        est,
        tuple(common),
        len(df),
        verdict,
        f"failed: {', '.join(failed)}" if failed else "",
        tuple(tests),
    )


@dataclass(frozen=True)
class GraphRefutation:
    edges: tuple[EdgeRefutation, ...]

    def counts(self) -> dict[str, int]:
        c = Counter(e.verdict for e in self.edges)
        return {k: c.get(k, 0) for k in ("robust", "fragile", "inconclusive")}

    def against_truth(self, truth_edges: Iterable[tuple[str, str, int]]) -> dict[str, dict]:
        """Verdict counts split by whether the edge is in the ground truth."""
        truth = {(p, c) for p, c, _ in truth_edges}
        out: dict[str, dict] = {}
        for label, rows in (
            ("true_edges", [e for e in self.edges if (e.source, e.target) in truth]),
            ("false_edges", [e for e in self.edges if (e.source, e.target) not in truth]),
        ):
            c = Counter(e.verdict for e in rows)
            out[label] = {"n": len(rows)} | {
                k: c.get(k, 0) for k in ("robust", "fragile", "inconclusive")
            }
        return out

    def to_dict(self) -> dict[str, object]:
        return {"counts": self.counts(), "edges": [e.to_dict() for e in self.edges]}


def refute_graph(
    frame: CausalFrame | pd.DataFrame,
    graph: DiscoveredGraph,
    seed: int | None = None,
    num_simulations: int = 20,
) -> GraphRefutation:
    """Refute every directed cross-variable edge of ``graph`` (at its smallest lag)."""
    edges: dict[tuple[str, str], int] = {}
    for lk in graph.cross_links():
        if lk.kind == "directed":
            key = (lk.source, lk.target)
            edges[key] = min(lk.lag, edges.get(key, lk.lag))
    results = tuple(
        refute_edge(frame, graph, s, t, lag, seed, num_simulations)
        for (s, t), lag in sorted(edges.items())
    )
    return GraphRefutation(results)
