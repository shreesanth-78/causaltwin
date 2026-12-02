"""Sliding-window discovery, aggregation across windows and event-based orientation.

See ``docs/methodology.md`` sections 2.3 and 2.4.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace

import networkx as nx
import numpy as np
import pandas as pd

from causaltwin.discovery.constraints import edge_allowed
from causaltwin.discovery.graph import DiscoveredGraph, Link
from causaltwin.discovery.pcmci import lag_asymmetry, pcmciplus_links
from causaltwin.ingest import CausalFrame

METHODS = ("pcmciplus", "pc", "granger")


@dataclass(frozen=True)
class DiscoveryConfig:
    method: str = "pcmciplus"
    tau_max: int = 1
    alpha: float = 0.05
    ci_test: str = "parcorr"
    window: int | None = 1440
    step: int = 720
    min_support: float = 0.5
    orient_with_events: bool = True
    event_regimes: bool = False
    log_skewed: bool = True
    regime_pad: tuple[int, int] = (60, 120)

    def __post_init__(self) -> None:
        if self.method not in METHODS:
            raise ValueError(f"Unknown method {self.method!r}; expected one of {METHODS}")
        if not 0 < self.min_support <= 1:
            raise ValueError("min_support must be in (0, 1]")
        if self.tau_max < 1:
            raise ValueError("tau_max must be >= 1")


def _run_method(config: DiscoveryConfig, df: pd.DataFrame, roles: Mapping[str, str]) -> list[Link]:
    if config.method == "pcmciplus":
        return pcmciplus_links(df, roles, config.tau_max, config.alpha, config.ci_test)
    from causaltwin.discovery.baselines import granger_links, pc_links

    runner: Callable[..., list[Link]] = pc_links if config.method == "pc" else granger_links
    return runner(df, roles, config.tau_max, config.alpha)


def discover(frame: CausalFrame, config: DiscoveryConfig | None = None) -> DiscoveredGraph:
    """Discover a lagged causal graph from ``frame``."""
    config = config or DiscoveryConfig()
    roles = frame.roles
    size = config.window or len(frame)
    windows = list(frame.windows(size, config.step))

    sliding = [_discover_window(config, win, roles) for _, win in windows]
    groups = [sliding]
    segments: list[tuple[int, int]] = []
    if config.event_regimes and frame.events:
        segments = event_regime_segments(frame, *config.regime_pad, min_len=4 * config.tau_max + 20)
        regimes = [_discover_window(config, frame.slice(a, b), roles) for a, b in segments]
        if regimes:
            groups.append(regimes)

    links = _aggregate(groups, config.min_support)
    full_df, dropped = frame.for_discovery(log_skewed=config.log_skewed)
    oriented: Counter[str] = Counter()
    if config.orient_with_events:
        links, oriented = orient_undirected(links, full_df, roles)

    settings = {
        "method": config.method,
        "tau_max": config.tau_max,
        "alpha": config.alpha,
        "ci_test": config.ci_test,
        "window": size,
        "step": config.step,
        "min_support": config.min_support,
        "orient_with_events": config.orient_with_events,
        "event_regimes": [list(seg) for seg in segments],
        "log_skewed": config.log_skewed,
        "oriented_by_events": oriented["events"],
        "oriented_by_lag_asymmetry": oriented["lag"],
    }
    return DiscoveredGraph(
        variables=frame.columns,
        links=links,
        method=config.method,
        settings=settings,
        dropped=tuple(dropped),
        n_windows=len(windows),
    )


WindowResult = tuple[set[str], list[Link]]


def _discover_window(
    config: DiscoveryConfig, win: CausalFrame, roles: Mapping[str, str]
) -> WindowResult:
    df, _ = win.for_discovery(log_skewed=config.log_skewed)
    return set(df.columns), _run_method(config, df, roles)


def event_regime_segments(
    frame: CausalFrame, pre: int, post: int, min_len: int = 0
) -> list[tuple[int, int]]:
    """Positional ``[start, stop)`` segments around active events, padded and merged."""
    if not frame.events:
        return []
    active = (frame.data[list(frame.events)].to_numpy() > 0).any(axis=1)
    n = len(active)
    segments: list[list[int]] = []
    t = 0
    while t < n:
        if not active[t]:
            t += 1
            continue
        start = t
        while t < n and active[t]:
            t += 1
        a, b = max(0, start - pre), min(n, t + post)
        if segments and a <= segments[-1][1]:
            segments[-1][1] = max(segments[-1][1], b)
        else:
            segments.append([a, b])
    return [(a, b) for a, b in segments if b - a >= min_len]


def _support(group: list[WindowResult], key, a: str, b: str) -> float:
    eligible = [links for cols, links in group if a in cols and b in cols]
    if not eligible:
        return 0.0
    return sum(1 for links in eligible if any(key(lk) for lk in links)) / len(eligible)


def _aggregate(groups: list[list[WindowResult]], min_support: float) -> list[Link]:
    """Keep links found in >= ``min_support`` of the windows of at least one group
    (sliding windows, event regimes) where both endpoints vary."""
    lagged: dict[tuple[str, str, int], list[Link]] = defaultdict(list)
    contemp: dict[frozenset[str], list[Link]] = defaultdict(list)
    for group in groups:
        for _, links in group:
            for lk in links:
                if lk.lag > 0:
                    lagged[(lk.source, lk.target, lk.lag)].append(lk)
                else:
                    contemp[lk.pair].append(lk)

    out: list[Link] = []
    for (s, t, lag), found in lagged.items():

        def same(lk: Link, s=s, t=t, lag=lag) -> bool:
            return (lk.source, lk.target, lk.lag) == (s, t, lag)

        support = max(_support(g, same, s, t) for g in groups)
        if support >= min_support:
            out.append(_merge(found, s, t, lag, "directed", support))

    for pair, found in contemp.items():
        a, b = sorted(pair)

        def adjacent(lk: Link, pair=pair) -> bool:
            return lk.lag == 0 and lk.pair == pair

        support = max(_support(g, adjacent, a, b) for g in groups)
        if support < min_support:
            continue
        votes = Counter(
            (lk.source, lk.target) if lk.kind == "directed" else "undirected" for lk in found
        )
        ranked = votes.most_common()
        top, count = ranked[0]
        tie = len(ranked) > 1 and ranked[1][1] == count
        if top == "undirected" or tie:
            out.append(_merge(found, a, b, 0, "undirected", support))
        else:
            out.append(_merge(found, top[0], top[1], 0, "directed", support))
    return out


def _merge(found: list[Link], s: str, t: str, lag: int, kind: str, support: float) -> Link:
    return Link(
        s,
        t,
        lag,
        kind,  # type: ignore[arg-type]
        strength=float(np.median([lk.strength for lk in found])),
        pvalue=float(np.median([lk.pvalue for lk in found])),
        support=support,
    )


def orient_undirected(
    links: list[Link], df: pd.DataFrame, roles: Mapping[str, str]
) -> tuple[list[Link], Counter[str]]:
    """Orient residual undirected links: event ancestry first, then lag asymmetry."""
    events = [v for v, r in roles.items() if r == "event"]
    counts: Counter[str] = Counter()
    links = list(links)

    def event_ancestors() -> dict[str, set[str]]:
        g = nx.DiGraph()
        g.add_nodes_from(roles)
        g.add_edges_from(
            (lk.source, lk.target)
            for lk in links
            if lk.kind == "directed" and lk.source != lk.target
        )
        anc: dict[str, set[str]] = defaultdict(set)
        for ev in events:
            for d in nx.descendants(g, ev):
                anc[d].add(ev)
        return anc

    changed = True
    while changed:
        changed = False
        anc = event_ancestors()
        for idx, lk in enumerate(links):
            if lk.kind != "undirected":
                continue
            x, y = lk.source, lk.target
            only_x, only_y = anc[x] - anc[y], anc[y] - anc[x]
            direction = None
            if only_x and not only_y and edge_allowed(x, y, roles):
                direction = (x, y)
            elif only_y and not only_x and edge_allowed(y, x, roles):
                direction = (y, x)
            if direction:
                links[idx] = replace(lk, source=direction[0], target=direction[1], kind="directed")
                counts["events"] += 1
                changed = True
                break

    for idx, lk in enumerate(links):
        if lk.kind != "undirected":
            continue
        x, y = lk.source, lk.target
        if x not in df or y not in df:
            continue
        score = lag_asymmetry(df, x, y)
        s, t = (x, y) if score >= 0 else (y, x)
        if not edge_allowed(s, t, roles):
            s, t = t, s
        links[idx] = replace(lk, source=s, target=t, kind="directed")
        counts["lag"] += 1
    return links, counts
