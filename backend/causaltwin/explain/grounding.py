"""Grounding check: every number and named variable in a narrative must come from its facts.

Numbers are matched against the numeric values in the facts (including numbers inside fact
strings such as a court action "grow the DB pool to 42.5") at the precision they are
written, directly or as a percentage. Clock times must equal a clock string in the facts,
and ``vN`` must be the graph version. Variable and event names must be ones the facts refer
to (an event that happened, a node on a causal path, an off-normal metric, a changed
mechanism or a name used in a court action).
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from typing import Any

from causaltwin.explain.facts import NAMES

CLOCK = re.compile(r"Day \d+ \d{2}:\d{2}")
VERSION = re.compile(r"\bv(\d+)\b")
NUMBER = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(\s*%)?")
ALWAYS_ALLOWED = {"outage"}


def _leaves(obj: Any) -> Iterator[Any]:
    if isinstance(obj, Mapping):
        for v in obj.values():
            yield from _leaves(v)
    elif isinstance(obj, list | tuple):
        for v in obj:
            yield from _leaves(v)
    else:
        yield obj


def fact_numbers(facts: Mapping[str, Any]) -> list[float]:
    """Numeric leaves of the facts, plus numbers written inside string leaves."""
    out: list[float] = []
    for leaf in _leaves(facts):
        if isinstance(leaf, bool) or leaf is None:
            continue
        if isinstance(leaf, int | float):
            out.append(float(leaf))
        elif isinstance(leaf, str):
            out.extend(float(m.group(1)) for m in NUMBER.finditer(CLOCK.sub("", leaf)))
    return out


def _clocks(facts: Mapping[str, Any]) -> set[str]:
    return {leaf for leaf in _leaves(facts) if isinstance(leaf, str) and CLOCK.fullmatch(leaf)}


def referenced_names(facts: Mapping[str, Any]) -> set[str]:
    """Display names the facts give a narrative licence to mention."""
    keys: set[str] = set(facts.get("abnormal") or [])
    for e in [*(facts.get("active_events") or []), *(facts.get("recent_events") or [])]:
        keys.add(e["kind"])
    for path in facts.get("paths") or []:
        keys.update(path)
    drift = facts.get("drift") or {}
    keys.update(drift.get("changed_nodes") or [])
    names = {NAMES[k] for k in keys if k in NAMES} | ALWAYS_ALLOWED
    court = facts.get("court") or {}
    for text in (court.get("action"), court.get("naive_action")):
        if text:
            names |= {n for n in NAMES.values() if re.search(rf"\b{re.escape(n)}\b", text, re.I)}
    return {n.lower() for n in names}


def _matches(value: float, written: str, percent: bool, candidates: list[float]) -> bool:
    decimals = len(written.split(".")[1]) if "." in written else 0
    tol = 0.5 * 10**-decimals + 1e-9
    for v in candidates:
        if abs(v - value) <= tol:
            return True
        if percent and abs(v * 100 - value) <= tol:
            return True
    return False


def check(text: str, facts: Mapping[str, Any]) -> dict[str, Any]:
    """``{grounded, numbers_checked, unsupported_numbers, unsupported_terms}`` for ``text``."""
    unsupported_numbers: list[str] = []
    clocks = _clocks(facts)
    rest = text
    for m in CLOCK.finditer(text):
        if m.group(0) not in clocks:
            unsupported_numbers.append(m.group(0))
    rest = CLOCK.sub(" ", rest)

    version = facts.get("graph_version")
    for m in VERSION.finditer(rest):
        if int(m.group(1)) != version:
            unsupported_numbers.append(m.group(0))
    rest = VERSION.sub(" ", rest)

    candidates = fact_numbers(facts)
    checked = 0
    for m in NUMBER.finditer(rest):
        checked += 1
        written, percent = m.group(1), bool(m.group(2))
        if not _matches(float(written), written, percent, candidates):
            unsupported_numbers.append(written + ("%" if percent else ""))

    allowed = referenced_names(facts)
    unsupported_terms: list[str] = []
    lowered = text.lower()
    for name in sorted({n.lower() for n in NAMES.values()}, key=len, reverse=True):
        pattern = re.compile(rf"\b{re.escape(name)}\b")
        if pattern.search(lowered):
            if name not in allowed:
                unsupported_terms.append(name)
            lowered = pattern.sub(" ", lowered)

    return {
        "grounded": not unsupported_numbers and not unsupported_terms,
        "numbers_checked": checked,
        "unsupported_numbers": unsupported_numbers,
        "unsupported_terms": unsupported_terms,
    }


def check_narrative(narrative: Mapping[str, Any], facts: Mapping[str, Any]) -> dict[str, Any]:
    """Check the headline and every section; merged result plus per-section detail."""
    parts = [("headline", narrative["headline"])] + [
        (s["title"], s["text"]) for s in narrative["sections"]
    ]
    results = {title: check(text, facts) for title, text in parts}
    return {
        "grounded": all(r["grounded"] for r in results.values()),
        "numbers_checked": sum(r["numbers_checked"] for r in results.values()),
        "unsupported_numbers": [n for r in results.values() for n in r["unsupported_numbers"]],
        "unsupported_terms": sorted({t for r in results.values() for t in r["unsupported_terms"]}),
    }
