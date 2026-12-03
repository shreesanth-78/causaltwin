"""Run the Phase 2/3 evaluation and write a JSON report.

python -m causaltwin.model --out ../evaluation/model_report.json

Sections: discovery (the PCMCI+ graph on the seed's benchmark frame scored against the
simulator ground truth) and what-if (learned vs true ``P(outage)`` on the 14 default cases
for a ``gbm_linear`` model fitted on 7 days of history). Deterministic for a given ``--seed``;
timing is printed, not written.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main(argv: list[str] | None = None) -> None:
    from causaltwin.config import get_settings
    from causaltwin.discovery import benchmark_frame, discover, evaluate_graph
    from causaltwin.model import StructuralModel, compare_to_truth

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=get_settings().random_seed)
    parser.add_argument("--n-runs", type=int, default=50)
    parser.add_argument("--out", type=Path, default=Path("../evaluation/model_report.json"))
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    graph = discover(benchmark_frame(args.seed))
    ev = evaluate_graph(graph)
    print(f"discovery done ({time.perf_counter() - t0:.0f}s): F1 {ev.f1}")

    train = benchmark_frame(args.seed, n_steps=10080, n_events=40)
    model = StructuralModel.fit(train, graph, "gbm_linear", seed=args.seed)
    summary = compare_to_truth(model, seed=args.seed, n_runs=args.n_runs)
    print(
        f"what-if done ({time.perf_counter() - t0:.0f}s): "
        f"direction {summary.direction_accuracy:.4f} over {summary.n_cases} cases"
    )

    report = {
        "seed": args.seed,
        "discovery": {
            "method": graph.method,
            "f1": ev.f1,
            "precision": ev.directed.precision,
            "recall": ev.directed.recall,
            "shd": ev.shd,
            "orientation_accuracy": ev.orientation_accuracy,
            "n_edges": len(graph.directed_summary()),
            "missing": [list(e) for e in ev.missing],
            "extra": [list(e) for e in ev.extra],
        },
        "whatif": {
            "regressor": "gbm_linear",
            "train_steps": 10080,
            "n_runs": args.n_runs,
            "n_correct": sum(c.direction_correct for c in summary.cases),
            **summary.to_dict(),
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"report: {args.out}  ({time.perf_counter() - t0:.0f}s)")


if __name__ == "__main__":
    main()
