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


REPORTS = ("model_report", "court_report", "confidence_report")


def _metric(
    id_: str, label: str, value: Any, display: str, file: str, field: str, detail: str = ""
) -> dict[str, Any]:
    return {
        "id": id_,
        "label": label,
        "value": value,
        "display": display,
        "detail": detail,
        "source": {"file": f"evaluation/{file}.json", "field": field},
    }


def _pct(x: float) -> str:
    return f"{round(x * 100)}%"


def headline_metrics(
    model: dict[str, Any] | None, court: dict[str, Any] | None, conf: dict[str, Any] | None
) -> list[dict[str, Any]]:
    """Evaluated headline numbers, each with the report file and field it was read from."""
    out: list[dict[str, Any]] = []
    if model:
        d, w = model["discovery"], model["whatif"]
        out.append(
            _metric(
                "graph_f1",
                "Graph F1",
                d["f1"],
                f"{d['f1']:.2f}",
                "model_report",
                "discovery.f1",
                f"precision {d['precision']:.2f}, recall {d['recall']:.2f}",
            )
        )
        out.append(
            _metric(
                "whatif_direction",
                "What-if direction accuracy",
                w["direction_accuracy"],
                f"{w['direction_accuracy']:.2f}",
                "model_report",
                "whatif.direction_accuracy",
                f"{w['n_correct']}/{w['n_cases']} cases",
            )
        )
    if court:
        c, n = court["overall"]["causal"], court["overall"]["naive"]
        out.append(
            _metric(
                "causal_prevention",
                "Causal prevention rate",
                c["prevention_rate"],
                _pct(c["prevention_rate"]),
                "court_report",
                "overall.causal.prevention_rate",
                f"trap rate {_pct(c['trap_rate'])}",
            )
        )
        out.append(
            _metric(
                "naive_prevention",
                "Naive prevention rate",
                n["prevention_rate"],
                _pct(n["prevention_rate"]),
                "court_report",
                "overall.naive.prevention_rate",
                f"trap rate {_pct(n['trap_rate'])}",
            )
        )
        out.append(
            _metric(
                "incidents",
                "Incidents evaluated",
                court["evaluated_incidents"],
                f"{court['evaluated_incidents']}/{court['total_incidents']}",
                "court_report",
                "evaluated_incidents",
                f"{court['no_incident_count']} no_incident",
            )
        )
    if conf:
        drift = conf["drift"]
        runs = len(drift.get("runs", [])) // 2 or drift["detected"]
        out.append(
            _metric(
                "drift_detected",
                "Drift detected",
                drift["detected"],
                f"{drift['detected']}/{runs}",
                "confidence_report",
                "drift.detected",
                f"{drift['false_alarms']} false alarms",
            )
        )
        out.append(
            _metric(
                "drift_relearn_f1",
                "Graph F1 after a regime shift",
                drift["mean_new_f1_after"],
                f"{drift['mean_old_f1_after']:.2f} → {drift['mean_new_f1_after']:.2f}",
                "confidence_report",
                "drift.mean_old_f1_after, drift.mean_new_f1_after",
                "stale graph → re-learned graph",
            )
        )
    return out


def benchmark_scoreboard() -> dict[str, Any]:
    """Evaluated headline metrics with provenance, plus the court and confidence detail.

    Any report that is missing or unreadable is listed in ``missing`` and its metrics are
    left out rather than replaced by placeholders.
    """
    model = load_report("model_report")
    court = load_report("court_report")
    conf = load_report("confidence_report")
    loaded = {"model_report": model, "court_report": court, "confidence_report": conf}
    out: dict[str, Any] = {
        "metrics": headline_metrics(model, court, conf),
        "missing": [f"evaluation/{n}.json" for n, r in loaded.items() if not r],
        "court": None,
        "confidence": None,
    }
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
