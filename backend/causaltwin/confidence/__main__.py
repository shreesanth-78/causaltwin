"""Run the Phase 5 confidence evaluation and write a JSON report.

python -m causaltwin.confidence --out ../evaluation/confidence_report.json

Sections: bootstrap stability calibration, DoWhy refutations against the ground truth,
effect-interval coverage on the 14 what-if cases, and drift detection on shift/control
streams. Deterministic for a given ``--seed``; timing is printed, not written.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np


def _direction(x: float) -> int:
    return 0 if abs(x) < 0.02 else int(np.sign(x))


def interval_section(model, ensemble, seed: int, n_runs: int) -> dict:
    from causaltwin.confidence import effect_interval
    from causaltwin.ingest import from_simulation
    from causaltwin.model.evaluation import DEFAULT_CASES
    from causaltwin.simulator import Intervention, get_scenario, simulate

    cases = []
    for name, ivs in DEFAULT_CASES:
        sc = get_scenario(name)
        win = sc.incident_window
        obs = simulate(sc, seed, 50)
        do = simulate(sc, seed, 50, [Intervention(k, v) for k, v in ivs.items()])
        truth = obs.outage_probability(win) - do.outage_probability(win)
        ei = effect_interval(
            model, ensemble, from_simulation(obs), ivs, win, win[0] - 60, n_runs, seed
        )
        cases.append(
            {
                "scenario": name,
                "interventions": ivs,
                "true_effect": round(truth, 4),
                **ei.to_dict(),
                "covers_truth": bool(ei.contains(truth)),
                "direction_correct": _direction(truth) == _direction(ei.effect),
            }
        )
    n = len(cases)
    return {
        "coverage": round(sum(c["covers_truth"] for c in cases) / n, 4),
        "direction_accuracy": round(sum(c["direction_correct"] for c in cases) / n, 4),
        "mean_width": round(
            float(np.mean([c["effect_interval"][1] - c["effect_interval"][0] for c in cases])), 4
        ),
        "significant": sum(c["significant"] for c in cases),
        "cases": cases,
    }


def drift_section(model, graph, seeds: list[int]) -> dict:
    from causaltwin.confidence import monitor
    from causaltwin.ingest import from_simulation
    from causaltwin.simulator import REGIME_SHIFTS, random_scenario, simulate, truth_edges

    shift = REGIME_SHIFTS["cache_bypass_cpu_db"]
    switch = 4320
    runs = []
    for s in seeds:
        sc = random_scenario(s, 8640, 24)
        for kind, regimes, after in (
            ("shift", [(switch, shift)], truth_edges(shift)),
            ("control", [], truth_edges()),
        ):
            rep = monitor(
                model,
                graph,
                from_simulation(simulate(sc, s, regimes=regimes)),
                truth_before=truth_edges(),
                truth_after=after,
                true_change_point=switch if kind == "shift" else None,
            )
            d = rep.to_dict()
            d.pop("new_graph")
            d["scan"].pop("flagged_windows")
            runs.append({"seed": s, "stream": kind, **d})
    shifts = [r for r in runs if r["stream"] == "shift"]
    controls = [r for r in runs if r["stream"] == "control"]
    added = ["cpu_util", "db_connections"]
    removed = ["config_push", "cache_hit_rate"]
    return {
        "shift": "cache_bypass_cpu_db",
        "switch_at": switch,
        "detected": sum(r["scan"]["drift"] for r in shifts),
        "false_alarms": sum(r["scan"]["drift"] for r in controls),
        "exact_change_point": sum(r["scan"]["change_point"] == switch for r in shifts),
        "db_connections_flagged": sum(
            "db_connections" in r["scan"]["changed_nodes"] for r in shifts
        ),
        "relearned_adds_cpu_db": sum(added in r["edges_added"] for r in shifts),
        "relearned_removes_config_cache": sum(removed in r["edges_removed"] for r in shifts),
        "mean_old_f1_after": round(
            float(np.mean([r["scores"]["old_graph_f1_after"] for r in shifts])), 4
        ),
        "mean_new_f1_after": round(
            float(np.mean([r["scores"].get("new_graph_f1_after", np.nan) for r in shifts])), 4
        ),
        "runs": runs,
    }


def main(argv: list[str] | None = None) -> None:
    from causaltwin.confidence import ModelEnsemble, bootstrap_stability, refute_graph
    from causaltwin.config import get_settings
    from causaltwin.discovery import benchmark_frame, discover
    from causaltwin.model import StructuralModel
    from causaltwin.simulator import EDGES

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=get_settings().random_seed)
    parser.add_argument("--n-boot", type=int, default=20)
    parser.add_argument("--ensemble", type=int, default=5)
    parser.add_argument("--n-runs", type=int, default=30)
    parser.add_argument("--drift-seeds", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("../evaluation/confidence_report.json"))
    args = parser.parse_args(argv)
    seed = args.seed

    started = time.time()
    frame = benchmark_frame(seed)
    graph = discover(frame)
    train = benchmark_frame(seed, n_steps=10080, n_events=40)
    model = StructuralModel.fit(train, graph, seed=seed)

    stability = bootstrap_stability(frame, graph, n_boot=args.n_boot, seed=seed)
    print(f"stability done ({time.time() - started:.0f}s)", flush=True)
    refutation = refute_graph(frame, graph, seed=seed)
    print(f"refutation done ({time.time() - started:.0f}s)", flush=True)
    ensemble = ModelEnsemble.fit(train, graph, k=args.ensemble, seed=seed)
    intervals = interval_section(model, ensemble, seed, args.n_runs)
    print(f"intervals done ({time.time() - started:.0f}s)", flush=True)
    drift = drift_section(model, graph, [seed + 1000 * (i + 1) for i in range(args.drift_seeds)])
    print(f"drift done ({time.time() - started:.0f}s)", flush=True)

    report = {
        "seed": seed,
        "stability": {
            "n_boot": args.n_boot,
            "calibration": stability.calibration(EDGES),
            "edges": [e.to_dict() for e in stability.graph_edges()],
        },
        "refutation": {
            "counts": refutation.counts(),
            "against_truth": refutation.against_truth(EDGES),
            "edges": [e.to_dict() for e in refutation.edges],
        },
        "intervals": {"ensemble": args.ensemble, "n_runs": args.n_runs, **intervals},
        "drift": drift,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    cal = report["stability"]["calibration"]
    print(
        "stability precision high/medium/low: "
        + " / ".join(f"{cal[b]['precision']} (n={cal[b]['n']})" for b in ("high", "medium", "low"))
    )
    print(f"refutation vs truth: {report['refutation']['against_truth']}")
    print(
        f"intervals: coverage {intervals['coverage']}, direction {intervals['direction_accuracy']},"
        f" mean width {intervals['mean_width']}"
    )
    print(
        f"drift: detected {drift['detected']}/{args.drift_seeds}, false alarms "
        f"{drift['false_alarms']}/{args.drift_seeds}, F1 {drift['mean_old_f1_after']} -> "
        f"{drift['mean_new_f1_after']}"
    )
    print(f"report: {args.out}  ({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
