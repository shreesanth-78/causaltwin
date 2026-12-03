"""Optional LLM rephrasing of the grounded narrative (``NARRATION_MODE=llm``).

The model only rewrites text that ``narrative.narrate`` already produced from the facts. It
never sees a question to answer or a decision to make: the recommendation in the draft is
the Intervention Court's. Its output is accepted only if it keeps the same sections and
passes ``grounding.check``; otherwise the caller falls back to the mock text.

Configuration uses the generic settings only: ``LLM_PROVIDER`` is the base URL of a service
that speaks the common chat-completions JSON protocol (``POST {base}/chat/completions`` with
``model`` and ``messages``), ``LLM_API_KEY`` its bearer key and ``LLM_MODEL`` the model
name. Requests use the standard library, so no SDK is required.
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from causaltwin.explain.grounding import check_narrative

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]

INSTRUCTIONS = (
    "You rewrite an incident summary for on-call engineers so it reads naturally. "
    "Use only the draft and the facts you are given. Keep every number exactly as written in "
    "the draft, do not add numbers, causes, variables or recommendations, and do not change "
    "which action was recommended. Reply with JSON only: "
    '{"headline": str, "sections": [{"title": str, "text": str}]} using the same titles '
    "in the same order."
)
TIMEOUT_S = 20


class LLMError(RuntimeError):
    """The provider failed or its reply was unusable; callers fall back to the mock text."""


def http_transport(url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 - configured URL
        return json.loads(resp.read().decode())


def configured(provider: str, api_key: str, model: str) -> bool:
    return bool(provider and api_key and model)


def rephrase(
    draft: Mapping[str, Any],
    facts: Mapping[str, Any],
    *,
    provider: str,
    api_key: str,
    model: str,
    transport: Transport = http_transport,
) -> dict[str, Any]:
    """Rephrased ``{headline, sections}``; raises ``LLMError`` if it is not grounded."""
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "facts": facts,
                        "draft": {"headline": draft["headline"], "sections": draft["sections"]},
                    },
                    default=str,
                ),
            },
        ],
    }
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
    try:
        reply = transport(provider.rstrip("/") + "/chat/completions", headers, payload)
        content = reply["choices"][0]["message"]["content"].strip()
        if content.startswith("```"):
            content = content.strip("`").removeprefix("json").strip()
        out = json.loads(content)
        sections = [{"title": str(s["title"]), "text": str(s["text"])} for s in out["sections"]]
        candidate = {"headline": str(out["headline"]), "sections": sections}
    except LLMError:
        raise
    except Exception as exc:  # noqa: BLE001 - any provider or parsing failure falls back
        raise LLMError(f"provider error: {type(exc).__name__}: {exc}") from exc

    titles = [s["title"] for s in draft["sections"]]
    if [s["title"] for s in candidate["sections"]] != titles:
        raise LLMError("reply changed the section titles")
    grounding = check_narrative(candidate, facts)
    if not grounding["grounded"]:
        bad = grounding["unsupported_numbers"] + grounding["unsupported_terms"]
        raise LLMError(f"reply not grounded in the facts: {', '.join(map(str, bad))}")
    return candidate
