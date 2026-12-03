"""Grounded incident narrative from live-session facts (``NARRATION_MODE=mock``).

Every statement is filled in from the facts passed in (telemetry, events, the learned
graph, drift and court results), so each number can be traced back to the session. An LLM
provider can later rephrase the same facts; the facts stay the single source of truth.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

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


def fmt(name: str, value: float) -> str:
    if name == "cache_hit_rate":
        return f"{value:.2f}"
    if name == "error_rate":
        return f"{value * 100:.1f} %"
    return f"{value:.0f}{UNITS.get(name, '')}"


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


ABNORMAL_SD = 3.0  # |now - normal| in robust sd units that counts as off normal


def deviation(now: float, normal: float, spread: float) -> float:
    return (now - normal) / spread if spread > 0 else 0.0


def narrate(facts: Mapping[str, Any]) -> dict[str, Any]:
    """Headline, severity and sections built only from ``facts`` (see ``live.narrative``)."""
    now: Mapping[str, float] = facts["metrics_now"]
    normal: Mapping[str, float] = facts["metrics_normal"]
    spread: Mapping[str, float] = facts["metrics_spread"]
    active: Sequence[Mapping[str, Any]] = facts["active_events"]
    recent: Sequence[Mapping[str, Any]] = facts["recent_events"]
    share = float(facts["outage_share_hour"])
    outage_now = bool(facts["outage_now"])

    devs = {k: deviation(now[k], normal[k], spread[k]) for k in now}
    abnormal = sorted(
        (k for k, d in devs.items() if abs(d) >= ABNORMAL_SD), key=lambda k: -abs(devs[k])
    )

    if outage_now or share >= 0.2:
        severity = "critical"
    elif active or share > 0 or abnormal:
        severity = "warning"
    else:
        severity = "ok"

    sections: list[dict[str, str]] = []

    # 1. What is happening.
    parts = []
    if active:
        parts.append(
            "Active: "
            + "; ".join(
                f"{NAMES[e['kind']]} (magnitude {e['magnitude']:.2f}, "
                f"{facts['time'] - e['start']} min in, {e['end'] - facts['time']} min left)"
                for e in active
            )
            + "."
        )
    elif recent:
        parts.append(
            "No incident is active; the last one ("
            + ", ".join(NAMES[e["kind"]] for e in recent)
            + f") ended {facts['time'] - max(e['end'] for e in recent)} min ago."
        )
    else:
        parts.append("No incident is active or recent.")
    parts.append(
        ("The service is in outage now" if outage_now else "The service is up now")
        + f"; outage in {share * 100:.0f} % of the last hour."
    )
    if abnormal:
        parts.append(
            "Off normal: "
            + ", ".join(
                f"{NAMES[k]} {fmt(k, now[k])} (normal {fmt(k, normal[k])})" for k in abnormal[:4]
            )
            + "."
        )
    sections.append({"title": "What is happening", "text": " ".join(parts)})

    # 2. Why: learned causal paths from the active (or recent) events to the outage.
    paths = facts.get("paths") or []
    if paths:
        lines = []
        for path in paths:
            hops = []
            for node in path:
                if node in now and node != "outage":
                    hops.append(
                        f"{NAMES[node]} ({fmt(node, normal[node])} → {fmt(node, now[node])})"
                    )
                else:
                    hops.append(NAMES[node])
            lines.append(" → ".join(hops))
        why = "Along the learned causal graph: " + "; ".join(lines) + "."
    elif active or recent:
        why = "The learned graph has no directed path from the current events to the outage."
    else:
        why = "Nothing to explain: no incident is driving the metrics."
    sections.append({"title": "Why (learned causal path)", "text": why})

    # 3. The fix, if the court has been asked since the incident began.
    court = facts.get("court")
    if court:
        text = (
            f"At {court['clock']} the twin recommended {court['action']} "
            f"(cost {court['cost']:.2f}), predicting risk "
            f"{court['risk_before'] * 100:.0f} % → {court['risk_after'] * 100:.0f} %."
        )
        verdicts = court.get("verdicts") or {}
        if "causal" in verdicts:
            v = verdicts["causal"]
            text += (
                f" In forks of the true simulator it was judged {v['verdict'].replace('_', ' ')}"
                f" ({v['true_risk_before'] * 100:.0f} % → {v['true_risk_after'] * 100:.0f} %)."
            )
        if court.get("naive_action"):
            text += f" The naive baseline proposed {court['naive_action']}"
            if "naive" in verdicts:
                text += f", judged {verdicts['naive']['verdict'].replace('_', ' ')}"
            text += "."
    elif severity == "ok":
        text = "No action needed."
    else:
        text = (
            "Run the Intervention Court to get the smallest fix and test it against the naive one."
        )
    sections.append({"title": "Recommended fix", "text": text})

    # 4. Model health.
    health = [f"Graph v{facts['graph_version']}, regime {facts['regime'] or 'base'}."]
    drift = facts.get("drift")
    if drift:
        health.append(f"Last drift scan: {drift['status'].replace('_', ' ')}.")
        if drift.get("changed_nodes"):
            health.append("Changed mechanisms: " + ", ".join(drift["changed_nodes"]) + ".")
    else:
        health.append("No drift scan yet.")
    sections.append({"title": "Model health", "text": " ".join(health)})

    if severity == "critical":
        cause = NAMES[active[0]["kind"]] if active else "an unexplained shift"
        headline = f"Outage: driven by {cause}"
    elif severity == "warning":
        headline = (
            f"Elevated risk: {NAMES[active[0]['kind']]} in progress"
            if active
            else "Recovering: metrics still off normal"
            if abnormal
            else "Recovering from a recent incident"
        )
    else:
        headline = "All clear: metrics within normal range"
    return {"headline": headline, "severity": severity, "sections": sections}
