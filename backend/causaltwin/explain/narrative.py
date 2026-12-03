"""Deterministic incident narrative from ``NarrativeFacts`` (``NARRATION_MODE=mock``).

Every sentence is a template filled from the facts, and every number is a fact value
rendered with ``fmt`` or as a percentage, so ``grounding.check`` passes by construction.
No model calls, no external services, no decisions: the recommendation shown is the one
the Intervention Court already produced.
"""

from __future__ import annotations

from typing import Any

from causaltwin.explain.facts import NAMES, NarrativeFacts, fmt

SECTION_TITLES = (
    "What is happening",
    "Why (learned causal path)",
    "Recommended fix",
    "Model health",
)


def pct(p: float) -> str:
    return f"{p * 100:.0f} %"


def severity_of(facts: NarrativeFacts) -> str:
    if facts["outage_now"] or facts["outage_share_hour"] >= 0.2:
        return "critical"
    if facts["active_events"] or facts["outage_share_hour"] > 0 or facts["abnormal"]:
        return "warning"
    return "ok"


def _happening(facts: NarrativeFacts) -> str:
    now, normal = facts["metrics_now"], facts["metrics_normal"]
    active, recent = facts["active_events"], facts["recent_events"]
    parts = []
    if active:
        parts.append(
            "Active: "
            + "; ".join(
                f"{NAMES[e['kind']]} (magnitude {e['magnitude']:.2f}, "
                f"{e['elapsed_min']} min in, {e['remaining_min']} min left)"
                for e in active
            )
            + "."
        )
    elif recent:
        last = min(recent, key=lambda e: e["ended_min_ago"])
        parts.append(
            "No incident is active; the last one ("
            + ", ".join(NAMES[e["kind"]] for e in recent)
            + f") ended {last['ended_min_ago']} min ago."
        )
    else:
        parts.append("No incident is active or recent.")
    parts.append(
        ("The service is in outage now" if facts["outage_now"] else "The service is up now")
        + f"; outage in {pct(facts['outage_share_hour'])} of the last hour."
    )
    if facts["abnormal"]:
        parts.append(
            "Off normal: "
            + ", ".join(
                f"{NAMES[k]} {fmt(k, now[k])} (normal {fmt(k, normal[k])})"
                for k in facts["abnormal"][:4]
            )
            + "."
        )
    return " ".join(parts)


def _why(facts: NarrativeFacts) -> str:
    now, normal = facts["metrics_now"], facts["metrics_normal"]
    if facts["paths"]:
        lines = []
        for path in facts["paths"]:
            hops = []
            for node in path:
                if node in now and node in facts["abnormal"]:
                    hops.append(
                        f"{NAMES[node]} ({fmt(node, normal[node])} → {fmt(node, now[node])})"
                    )
                else:
                    hops.append(NAMES[node])
            lines.append(" → ".join(hops))
        return "Along the learned causal graph: " + "; ".join(lines) + "."
    if facts["active_events"] or facts["recent_events"]:
        return "The learned graph has no directed path from the current events to the outage."
    return "Nothing to explain: no incident is driving the metrics."


def _fix(facts: NarrativeFacts, severity: str) -> str:
    court = facts["court"]
    if not court:
        if severity == "ok":
            return "No action needed."
        return (
            "Run the Intervention Court to get the smallest fix and test it against the naive one."
        )
    if not court.get("action"):
        text = f"At {court['clock']} the twin found no action that lowers the predicted risk."
    else:
        text = (
            f"At {court['clock']} the twin recommended: {court['action']} "
            f"(cost {court['cost']:.2f}), predicting risk "
            f"{pct(court['risk_before'])} → {pct(court['risk_after'])}."
        )
    verdicts = court.get("verdicts") or {}
    if "causal" in verdicts:
        v = verdicts["causal"]
        text += (
            f" In forks of the true simulator it was judged {v['verdict'].replace('_', ' ')}"
            f" ({pct(v['true_risk_before'])} → {pct(v['true_risk_after'])})."
        )
    if court.get("naive_action"):
        text += f" The naive baseline proposed {court['naive_action']}"
        if "naive" in verdicts:
            text += f", judged {verdicts['naive']['verdict'].replace('_', ' ')}"
        text += "."
    return text


def _health(facts: NarrativeFacts) -> str:
    parts = [f"Graph v{facts['graph_version']}, regime {facts['regime'] or 'base'}."]
    drift = facts["drift"]
    if drift:
        parts.append(f"Last drift scan: {drift['status'].replace('_', ' ')}.")
        if drift.get("changed_nodes"):
            parts.append(
                "Changed mechanisms: "
                + ", ".join(NAMES.get(n, n) for n in drift["changed_nodes"])
                + "."
            )
    else:
        parts.append("No drift scan yet.")
    return " ".join(parts)


def headline_of(facts: NarrativeFacts, severity: str) -> str:
    active = facts["active_events"]
    if severity == "critical":
        cause = NAMES[active[0]["kind"]] if active else "an unexplained shift"
        return f"Outage: driven by {cause}"
    if severity == "warning":
        if active:
            return f"Elevated risk: {NAMES[active[0]['kind']]} in progress"
        return (
            "Recovering: metrics still off normal"
            if facts["abnormal"]
            else "Recovering from a recent incident"
        )
    return "All clear: metrics within normal range"


def narrate(facts: NarrativeFacts) -> dict[str, Any]:
    """``{headline, severity, sections: [{title, text}]}`` built only from ``facts``."""
    severity = severity_of(facts)
    texts = (_happening(facts), _why(facts), _fix(facts, severity), _health(facts))
    return {
        "headline": headline_of(facts, severity),
        "severity": severity,
        "sections": [{"title": t, "text": x} for t, x in zip(SECTION_TITLES, texts, strict=True)],
    }
