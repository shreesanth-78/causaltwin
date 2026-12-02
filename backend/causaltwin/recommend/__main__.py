"""Run the Intervention Court and write a JSON report.

python -m causaltwin.recommend --seeds 10 --out ../evaluation/court_report.json
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main(argv: list[str] | None = None) -> None:
    from causaltwin.baseline import NaiveBaseline
    from causaltwin.config import get_settings
    from causaltwin.discovery import benchmark_frame, discover
    from causaltwin.model import StructuralModel
    from causaltwin.recommend import INCIDENT_SCENARIOS, run_court

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, default=10, help="incidents per scenario (N)")
    parser.add_argument("--seed", type=int, default=get_settings().random_seed)
    parser.add_argument("--scenarios", nargs="+", default=list(INCIDENT_SCENARIOS))
    parser.add_argument("--target", type=float, default=0.05)
    parser.add_argument("--out", type=Path, default=Path("../evaluation/court_report.json"))
    args = parser.parse_args(argv)

    started = time.time()
    graph = discover(benchmark_frame(args.seed))
    train = benchmark_frame(args.seed, n_steps=10080, n_events=40)
    model = StructuralModel.fit(train, graph, seed=args.seed)
    baseline = NaiveBaseline.fit(train, seed=args.seed)
    report = run_court(
        model, baseline, args.scenarios, args.seeds, base_seed=args.seed, target=args.target
    )
    result = report.to_dict() | {"elapsed_s": round(time.time() - started)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1))
    for method, s in result["overall"].items():
        print(
            f"{method:7s} prevented {s['prevention_rate']:.0%}  trap {s['trap_rate']:.0%}  "
            f"mean true reduction {s['mean_true_reduction']:.3f}  mean cost {s['mean_cost']:.2f}"
        )
    print(f"report: {args.out}")


if __name__ == "__main__":
    main()
