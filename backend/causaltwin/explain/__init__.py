"""Grounded explanations: facts -> deterministic narrative -> optional LLM rephrasing.

``explain(facts)`` is the entry point used by the API. It always builds the mock narrative,
optionally lets a configured LLM rephrase it, and reports how the text was produced and
whether it passed the grounding check.
"""

from __future__ import annotations

from typing import Any

from causaltwin.explain.facts import NAMES, NarrativeFacts, causal_paths, clock, fmt
from causaltwin.explain.grounding import check, check_narrative
from causaltwin.explain.llm import LLMError, Transport, configured, http_transport, rephrase
from causaltwin.explain.narrative import narrate


def explain(
    facts: NarrativeFacts,
    *,
    mode: str = "mock",
    provider: str = "",
    api_key: str = "",
    model: str = "",
    transport: Transport = http_transport,
) -> dict[str, Any]:
    """Narrative plus provenance: ``mode`` actually used, any ``fallback_reason``, grounding."""
    draft = narrate(facts)
    out: dict[str, Any] = {"mode": "mock", "requested_mode": mode, "fallback_reason": None}
    text: dict[str, Any] = draft
    if mode == "llm":
        if not configured(provider, api_key, model):
            out["fallback_reason"] = "LLM_PROVIDER, LLM_API_KEY and LLM_MODEL are not all set"
        else:
            try:
                text = draft | rephrase(
                    draft,
                    facts,
                    provider=provider,
                    api_key=api_key,
                    model=model,
                    transport=transport,
                )
                out["mode"] = "llm"
            except LLMError as exc:
                out["fallback_reason"] = str(exc)
    return out | text | {"grounding": check_narrative(text, facts)}


__all__ = [
    "NAMES",
    "LLMError",
    "NarrativeFacts",
    "causal_paths",
    "check",
    "check_narrative",
    "clock",
    "explain",
    "fmt",
    "narrate",
    "rephrase",
]
