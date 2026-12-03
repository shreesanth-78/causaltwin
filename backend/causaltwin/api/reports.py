"""Read-only access to the published evaluation reports in ``evaluation/``."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from causaltwin.config import get_settings

REPO_EVALUATION = Path(__file__).resolve().parents[3] / "evaluation"


def evaluation_dir() -> Path:
    configured = get_settings().evaluation_dir
    return Path(configured) if configured else REPO_EVALUATION


@lru_cache(maxsize=8)
def _load(path: str, mtime: float) -> dict[str, Any] | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_report(name: str) -> dict[str, Any] | None:
    """``evaluation/<name>.json`` as a dict, or ``None`` if it is missing or unreadable."""
    path = evaluation_dir() / f"{name}.json"
    if not path.is_file():
        return None
    return _load(str(path), path.stat().st_mtime)


def benchmark_edge_confidence(seed: int) -> dict[tuple[str, str], dict[str, Any]]:
    """Bootstrap stability and refutation per edge from the confidence report.

    The report covers the graph discovered on ``benchmark_frame(seed)``, i.e. the initial
    graph of a full (non-fast) live session with the same seed; empty otherwise.
    """
    report = load_report("confidence_report")
    if not report or report.get("seed") != seed:
        return {}
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for e in report.get("stability", {}).get("edges", []):
        out.setdefault((e["source"], e["target"]), {})["bootstrap"] = {
            "stability": e["stability"],
            "direction_agreement": e["direction_agreement"],
            "confidence": e["confidence"],
        }
    for e in report.get("refutation", {}).get("edges", []):
        out.setdefault((e["source"], e["target"]), {})["refutation"] = e | {
            "source_of_result": "confidence_report"
        }
    return out


def benchmark_scoreboard() -> dict[str, Any]:
    """Headline numbers from the court and confidence reports (``None`` parts if missing)."""
    court = load_report("court_report")
    conf = load_report("confidence_report")
    out: dict[str, Any] = {"court": None, "confidence": None}
    if court:
        keep = (
            "prevention_rate",
            "mitigation_rate",
            "trap_rate",
            "mean_cost",
            "mean_true_reduction",
            "root_cause_rate",
            "n",
            "n_no_incident",
        )
        out["court"] = {
            "seeds": len(court.get("seeds", [])),
            "scenarios": court.get("scenarios", []),
            "target": court.get("target"),
            "total_incidents": court.get("total_incidents"),
            "evaluated_incidents": court.get("evaluated_incidents"),
            "no_incident_count": court.get("no_incident_count"),
            "causal": {k: court["overall"]["causal"].get(k) for k in keep},
            "naive": {k: court["overall"]["naive"].get(k) for k in keep},
            "by_scenario": {
                name: {
                    "evaluated": sc.get("evaluated_incidents"),
                    "no_incident": sc.get("no_incident_count"),
                    "causal_prevention": sc.get("methods", {})
                    .get("causal", {})
                    .get("prevention_rate"),
                    "naive_prevention": sc.get("methods", {})
                    .get("naive", {})
                    .get("prevention_rate"),
                    "naive_trap": sc.get("methods", {}).get("naive", {}).get("trap_rate"),
                }
                for name, sc in court.get("by_scenario", {}).items()
            },
        }
    if conf:
        drift = conf.get("drift", {})
        out["confidence"] = {
            "seed": conf.get("seed"),
            "stability_calibration": conf.get("stability", {}).get("calibration"),
            "refutation": conf.get("refutation", {}).get("against_truth"),
            "intervals": {
                k: conf.get("intervals", {}).get(k)
                for k in ("coverage", "direction_accuracy", "mean_width", "significant")
            }
            | {"cases": len(conf.get("intervals", {}).get("cases", []))},
            "drift": {
                k: drift.get(k)
                for k in (
                    "shift",
                    "detected",
                    "false_alarms",
                    "exact_change_point",
                    "mean_old_f1_after",
                    "mean_new_f1_after",
                )
            }
            | {"runs_per_group": len(drift.get("runs", [])) // 2 or None},
        }
    return out
