"""Structured facts a narrative may use, and the helpers that render them.

The facts are the single source of truth for every explanation: the mock narrative fills
templates from them, an optional LLM may only rephrase that text, and ``grounding.check``
verifies that every number and named variable in the output can be traced back here.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from typing import Any, TypedDict

NAMES = {
    "traffic_spike": "traffic spike",
    "deploy": "deploy",
    "config_push": "config push",
    "traffic_rps": "traffic",
    "cpu_util": "CPU",
    "memory_util": "memory",
    "gc_pause_ms": "GC pause",
    "cache_hit_rate": "cache hit rate",
    "db_connections": "DB pool",
    "db_latency_ms": "DB latency",
    "api_latency_ms": "API latency",
    "error_rate": "error rate",
    "outage": "outage",
}

UNITS = {
    "traffic_rps": " req/s",
    "cpu_util": " %",
    "memory_util": " %",
    "gc_pause_ms": " ms",
    "db_connections": " %",
    "db_latency_ms": " ms",
    "api_latency_ms": " ms",
}

ABNORMAL_SD = 3.0  # |now - normal| in robust sd units that counts as off normal


class EventFact(TypedDict):
    kind: str
    start: int
    end: int
    magnitude: float
    label: str
    elapsed_min: int  # minutes since the event started (active events)
    remaining_min: int  # minutes until it ends (active events)
    ended_min_ago: int  # minutes since it ended (recent events)


class Verdict(TypedDict):
    method: str
    true_risk_before: float
    true_risk_after: float
    verdict: str


class CourtFact(TypedDict, total=False):
    time: int
    clock: str
    action: str | None
    cost: float
    risk_before: float
    risk_after: float
    naive_action: str | None
    verdicts: dict[str, Verdict] | None


class NarrativeFacts(TypedDict):
    time: int
    clock: str
    regime: str | None
    graph_version: int
    outage_now: bool
    outage_share_hour: float
    active_events: list[EventFact]
    recent_events: list[EventFact]
    metrics_now: dict[str, float]
    metrics_normal: dict[str, float]
    metrics_spread: dict[str, float]
    abnormal: list[str]  # metrics off normal, most deviant first
    paths: list[list[str]]  # learned causal paths from the incident events to the outage
    drift: dict[str, Any] | None
    court: CourtFact | None


def clock(minute: int) -> str:
    day, m = divmod(minute, 1440)
    return f"Day {day + 1} {m // 60:02d}:{m % 60:02d}"


def fmt(name: str, value: float) -> str:
    """How a metric value is written in a narrative (the grounding check accepts this)."""
    if name == "cache_hit_rate":
        return f"{value:.2f}"
    if name == "error_rate":
        return f"{value * 100:.1f} %"
    return f"{value:.0f}{UNITS.get(name, '')}"


def deviation(now: float, normal: float, spread: float) -> float:
    return (now - normal) / spread if spread > 0 else 0.0


def abnormal_metrics(
    now: dict[str, float], normal: dict[str, float], spread: dict[str, float]
) -> list[str]:
    devs = {k: deviation(now[k], normal[k], spread[k]) for k in now}
    return sorted(
        (k for k, d in devs.items() if abs(d) >= ABNORMAL_SD), key=lambda k: -abs(devs[k])
    )


def causal_paths(
    edges: Iterable[tuple[str, str]],
    sources: Iterable[str],
    target: str = "outage",
    via: Iterable[str] = (),
) -> list[list[str]]:
    """One directed path from each source to ``target`` in the learned graph.

    Prefers the longest simple path whose intermediate nodes are all in ``via`` (the
    metrics that are off normal right now), so the explanation follows the mechanism the
    data shows rather than a direct shortcut edge; otherwise the shortest path.
    """
    children: dict[str, list[str]] = {}
    for a, b in edges:
        children.setdefault(a, []).append(b)
    allowed = set(via)
    paths = []
    for src in sources:
        best: list[str] = []
        stack: list[list[str]] = [[src]]
        while stack:
            path = stack.pop()
            for nxt in sorted(children.get(path[-1], [])):
                if nxt == target:
                    if len(path) + 1 > len(best):
                        best = [*path, nxt]
                elif nxt in allowed and nxt not in path:
                    stack.append([*path, nxt])
        if len(best) > 2:
            paths.append(best)
            continue
        prev: dict[str, str | None] = {src: None}
        queue = deque([src])
        while queue:
            node = queue.popleft()
            if node == target:
                break
            for nxt in sorted(children.get(node, [])):
                if nxt not in prev:
                    prev[nxt] = node
                    queue.append(nxt)
        if target in prev:
            path, node = [], target
            while node is not None:
                path.append(node)
                node = prev[node]
            paths.append(path[::-1])
    return paths
