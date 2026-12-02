"""Fuse several discovered graphs into one with per-edge stability (methodology 3.3)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence

import numpy as np

from causaltwin.discovery.graph import DiscoveredGraph, Link


def fuse(graphs: Sequence[DiscoveredGraph], min_support: float = 0.5) -> DiscoveredGraph:
    """Keep summary edges adjacent in >= ``min_support`` of ``graphs``.

    Direction = majority vote (ties -> undirected), lag = most frequent lag of the winning
    direction, ``support`` = share of graphs containing the adjacency.
    """
    if not graphs:
        raise ValueError("Nothing to fuse")
    if not 0 < min_support <= 1:
        raise ValueError("min_support must be in (0, 1]")

    variables: list[str] = []
    for g in graphs:
        variables.extend(v for v in g.variables if v not in variables)

    # Per graph: one vote per adjacency (direction or undirected) + all links seen for it.
    votes: dict[frozenset[str], Counter] = defaultdict(Counter)
    seen: dict[frozenset[str], list[Link]] = defaultdict(list)
    self_links: dict[tuple[str, int], list[Link]] = defaultdict(list)
    for g in graphs:
        per_pair: dict[frozenset[str], set] = defaultdict(set)
        for lk in g.links:
            if lk.source == lk.target:
                self_links[(lk.source, lk.lag)].append(lk)
                continue
            per_pair[lk.pair].add((lk.source, lk.target) if lk.kind == "directed" else "undirected")
            seen[lk.pair].append(lk)
        for pair, kinds in per_pair.items():
            directed = [k for k in kinds if k != "undirected"]
            vote = directed[0] if len(directed) == 1 else "undirected"
            votes[pair][vote] += 1

    n = len(graphs)
    links: list[Link] = []
    for pair, counter in votes.items():
        support = sum(counter.values()) / n
        if support < min_support:
            continue
        ranked = counter.most_common()
        top, count = ranked[0]
        tie = len(ranked) > 1 and ranked[1][1] == count
        found = seen[pair]
        if top == "undirected" or tie:
            a, b = sorted(pair)
            links.append(_merge(found, a, b, 0, "undirected", support))
            continue
        s, t = top
        same_dir = [lk for lk in found if (lk.source, lk.target) == (s, t)]
        lag = Counter(lk.lag for lk in same_dir).most_common(1)[0][0]
        links.append(_merge(same_dir, s, t, lag, "directed", support))

    for (var, lag), found in self_links.items():
        support = len(found) / n
        if support >= min_support:
            links.append(_merge(found, var, var, lag, "directed", support))

    return DiscoveredGraph(
        variables=tuple(variables),
        links=links,
        method="fused",
        settings={
            "min_support": min_support,
            "n_graphs": n,
            "methods": sorted({g.method for g in graphs}),
        },
        n_windows=sum(g.n_windows for g in graphs),
    )


def _merge(found: list[Link], s: str, t: str, lag: int, kind: str, support: float) -> Link:
    return Link(
        s,
        t,
        lag,
        kind,  # type: ignore[arg-type]
        strength=float(np.median([lk.strength for lk in found])) if found else 0.0,
        pvalue=float(np.median([lk.pvalue for lk in found])) if found else 0.0,
        support=support,
    )


def stability_table(graph: DiscoveredGraph) -> list[dict[str, object]]:
    """Links of ``graph`` sorted by stability (support), strongest first."""
    rows = [lk.to_dict() for lk in graph.cross_links()]
    return sorted(rows, key=lambda r: (-float(r["support"]), -abs(float(r["strength"]))))
