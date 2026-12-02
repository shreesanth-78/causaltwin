"""Bootstrap edge stability over random contiguous subsamples (methodology 5.1)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

import numpy as np

from causaltwin.discovery.graph import DiscoveredGraph
from causaltwin.discovery.windowed import DiscoveryConfig, discover
from causaltwin.ingest import CausalFrame

HIGH, MEDIUM = 0.8, 0.5


@dataclass(frozen=True)
class EdgeStability:
    source: str
    target: str
    lag_mode: int
    stability: float  # share of resamples with the adjacency
    direction_agreement: float  # share of those pointing source -> target
    in_graph: bool  # present in the annotated graph

    @property
    def confidence(self) -> str:
        if self.stability >= HIGH and self.direction_agreement >= HIGH:
            return "high"
        if self.stability >= MEDIUM:
            return "medium"
        return "low"

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "target": self.target,
            "lag_mode": self.lag_mode,
            "stability": round(self.stability, 4),
            "direction_agreement": round(self.direction_agreement, 4),
            "confidence": self.confidence,
            "in_graph": self.in_graph,
        }


@dataclass(frozen=True)
class StabilityReport:
    n_boot: int
    fraction: float
    seed: int
    subsamples: tuple[tuple[int, int], ...]
    edges: tuple[EdgeStability, ...]
    graphs: tuple[DiscoveredGraph, ...] = field(default=(), repr=False, compare=False)

    def for_edge(self, source: str, target: str) -> EdgeStability | None:
        return next((e for e in self.edges if (e.source, e.target) == (source, target)), None)

    def graph_edges(self) -> list[EdgeStability]:
        return [e for e in self.edges if e.in_graph]

    def calibration(
        self, truth_edges: Iterable[tuple[str, str, int]]
    ) -> dict[str, dict[str, float]]:
        """Precision of the annotated graph's edges per confidence band."""
        truth = {(p, c) for p, c, _ in truth_edges if p != c}
        out: dict[str, dict[str, float]] = {}
        for band in ("high", "medium", "low"):
            rows = [e for e in self.graph_edges() if e.confidence == band]
            correct = sum((e.source, e.target) in truth for e in rows)
            out[band] = {
                "n": len(rows),
                "correct": correct,
                "precision": round(correct / len(rows), 4) if rows else float("nan"),
            }
        return out

    def to_dict(self) -> dict[str, object]:
        return {
            "n_boot": self.n_boot,
            "fraction": self.fraction,
            "seed": self.seed,
            "subsamples": [list(s) for s in self.subsamples],
            "edges": [e.to_dict() for e in self.edges],
        }


def subsample_windows(n: int, n_boot: int, fraction: float, seed: int) -> list[tuple[int, int]]:
    """``n_boot`` random contiguous ``[start, stop)`` blocks of ``fraction * n`` steps."""
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be in (0, 1]")
    if n_boot < 1:
        raise ValueError("n_boot must be >= 1")
    size = max(2, int(round(fraction * n)))
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n - size + 1, size=n_boot)
    return [(int(s), int(s) + size) for s in starts]


def bootstrap_stability(
    frame: CausalFrame,
    graph: DiscoveredGraph | None = None,
    config: DiscoveryConfig | None = None,
    n_boot: int = 20,
    fraction: float = 0.6,
    seed: int | None = None,
) -> StabilityReport:
    """Rediscover on ``n_boot`` contiguous subsamples and score every summary edge.

    Each subsample is discovered whole (no windowing) with the settings of ``config``. If
    ``graph`` is given, its edges are flagged ``in_graph`` (with stability 0 if never seen).
    """
    if seed is None:
        from causaltwin.config import get_settings

        seed = get_settings().random_seed
    base = config or DiscoveryConfig()
    sub_config = replace(base, window=None)
    windows = subsample_windows(len(frame), n_boot, fraction, seed)

    graphs: list[DiscoveredGraph] = []
    adjacency: Counter[frozenset[str]] = Counter()
    direction: dict[frozenset[str], Counter] = defaultdict(Counter)
    lags: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for a, b in windows:
        g = discover(frame.slice(a, b), sub_config)
        graphs.append(g)
        seen: dict[frozenset[str], set] = defaultdict(set)
        for lk in g.cross_links():
            if lk.kind == "directed":
                seen[lk.pair].add((lk.source, lk.target))
                lags[(lk.source, lk.target)][lk.lag] += 1
            else:
                seen[lk.pair].add("undirected")
        for pair, kinds in seen.items():
            adjacency[pair] += 1
            for k in kinds:
                if k != "undirected":
                    direction[pair][k] += 1

    graph_dirs = graph.directed_summary() if graph is not None else set()
    graph_pairs = {frozenset(e) for e in graph_dirs}
    edges: list[EdgeStability] = []
    for pair, count in adjacency.items():
        votes = direction[pair]
        a, b = sorted(pair)
        if votes:
            (s, t), n_dir = max(votes.items(), key=lambda kv: (kv[1], kv[0]))
        else:
            (s, t), n_dir = (a, b), 0
        # Report the graph's own orientation when the graph contains this pair.
        for e in graph_dirs:
            if frozenset(e) == pair:
                s, t = e
                n_dir = votes.get(e, 0)
                break
        lag_counter = lags.get((s, t))
        edges.append(
            EdgeStability(
                source=s,
                target=t,
                lag_mode=lag_counter.most_common(1)[0][0] if lag_counter else 0,
                stability=count / n_boot,
                direction_agreement=n_dir / count if count else 0.0,
                in_graph=pair in graph_pairs,
            )
        )
    for s, t in graph_dirs:
        if frozenset((s, t)) not in adjacency:
            edges.append(EdgeStability(s, t, 0, 0.0, 0.0, True))
    edges.sort(key=lambda e: (-e.stability, -e.direction_agreement, e.source, e.target))
    return StabilityReport(n_boot, fraction, seed, tuple(windows), tuple(edges), tuple(graphs))
