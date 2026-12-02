"""Run the Intervention Court and write a JSON report.

python -m causaltwin.recommend --seeds 10 --workers 4 --out ../evaluation/court_report.json

The report is identical for any ``--workers`` value; timing is printed but not written, so
repeated runs with the same seed produce byte-identical files.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path


def main(argv: list[str] | None = None) -> None:
    from causaltwin.baseline import NaiveBaseline
    from causaltwin.config import get_settings
    from causaltwin.discovery import benchmark_frame, discover
    from causaltwin.model import StructuralModel
    from causaltwin.recommend import DETECTION_DELAY, INCIDENT_SCENARIOS, run_court

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, default=10, help="incidents per scenario (N)")
    parser.add_argument("--seed", type=int, default=get_settings().random_seed)
    parser.add_argument("--scenarios", nargs="+", default=list(INCIDENT_SCENARIOS))
    parser.add_argument("--target", type=float, default=0.05)
    parser.add_argument("--detection-delay", type=int, default=DETECTION_DELAY)
    parser.add_argument(
        "--workers", type=int, default=min(4, os.cpu_count() or 1), help="parallel processes"
    )
    parser.add_argument("--out", type=Path, default=Path("../evaluation/court_report.json"))
    args = parser.parse_args(argv)

    started = time.time()
    graph = discover(benchmark_frame(args.seed))
    train = benchmark_frame(args.seed, n_steps=10080, n_events=40)
    model = StructuralModel.fit(train, graph, seed=args.seed)
    baseline = NaiveBaseline.fit(train, seed=args.seed)
    report = run_court(
        model,
        baseline,
        args.scenarios,
        args.seeds,
        base_seed=args.seed,
        target=args.target,
        detection_delay=args.detection_delay,
        workers=args.workers,
    )
    result = report.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    # Always LF, so the file on disk matches the committed bytes on every platform.
    args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")

    print(
        f"incidents: total {result['total_incidents']}, evaluated "
        f"{result['evaluated_incidents']}, no_incident {result['no_incident_count']}"
    )
    for method, s in result["overall"].items():
        print(
            f"{method:7s} prevented {s['prevention_rate']:.0%}  trap {s['trap_rate']:.0%}  "
            f"mean true reduction {s['mean_true_reduction']:.3f}  mean cost {s['mean_cost']:.2f}"
        )
    print(f"report: {args.out}  ({time.time() - started:.0f}s, {args.workers} workers)")


if __name__ == "__main__":
    main()
