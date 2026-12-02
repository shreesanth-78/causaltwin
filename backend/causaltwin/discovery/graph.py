"""Result types for causal discovery: lagged links and the discovered graph."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal

import networkx as nx

LinkKind = Literal["directed", "undirected"]


@dataclass(frozen=True)
class Link:
    """``source[t-lag] -> target[t]``. Undirected links only occur at lag 0."""

    source: str
    target: str
    lag: int
    kind: LinkKind = "directed"
    strength: float = 0.0
    pvalue: float = 0.0
    support: float = 1.0

    def __post_init__(self) -> None:
        if self.lag < 0:
            raise ValueError("lag must be >= 0")
        if self.kind == "undirected" and self.lag != 0:
            raise ValueError("Only contemporaneous links can be undirected")

    @property
    def pair(self) -> frozenset[str]:
        return frozenset((self.source, self.target))

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "target": self.target,
            "lag": self.lag,
            "kind": self.kind,
            "strength": round(self.strength, 6),
            "pvalue": self.pvalue,
            "support": round(self.support, 4),
        }


@dataclass
class DiscoveredGraph:
    variables: tuple[str, ...]
    links: list[Link]
    method: str
    settings: dict[str, object] = field(default_factory=dict)
    dropped: tuple[str, ...] = ()
    n_windows: int = 1

    def cross_links(self) -> list[Link]:
        return [lk for lk in self.links if lk.source != lk.target]

    def directed_summary(self) -> set[tuple[str, str]]:
        return {(lk.source, lk.target) for lk in self.cross_links() if lk.kind == "directed"}

    def undirected_summary(self) -> set[frozenset[str]]:
        directed_pairs = {frozenset(e) for e in self.directed_summary()}
        return {
            lk.pair
            for lk in self.cross_links()
            if lk.kind == "undirected" and lk.pair not in directed_pairs
        }

    def skeleton(self) -> set[frozenset[str]]:
        return {lk.pair for lk in self.cross_links()}

    def lagged_triples(self) -> set[tuple[str, str, int]]:
        return {
            (lk.source, lk.target, lk.lag) for lk in self.cross_links() if lk.kind == "directed"
        }

    def to_networkx(self) -> nx.DiGraph:
        """Summary graph; undirected links become a pair of edges with ``undirected=True``."""
        g = nx.DiGraph()
        g.add_nodes_from(self.variables)
        for lk in self.cross_links():
            attrs = {"undirected": lk.kind == "undirected"}
            if g.has_edge(lk.source, lk.target):
                g[lk.source][lk.target]["lags"].append(lk.lag)
            else:
                g.add_edge(lk.source, lk.target, lags=[lk.lag], **attrs)
            if lk.kind == "undirected" and not g.has_edge(lk.target, lk.source):
                g.add_edge(lk.target, lk.source, lags=[0], **attrs)
        return g

    def to_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "variables": list(self.variables),
            "dropped": list(self.dropped),
            "n_windows": self.n_windows,
            "settings": self.settings,
            "links": [lk.to_dict() for lk in sorted_links(self.links)],
        }


def sorted_links(links: Iterable[Link]) -> list[Link]:
    return sorted(links, key=lambda lk: (lk.target, lk.source, lk.lag, lk.kind))
