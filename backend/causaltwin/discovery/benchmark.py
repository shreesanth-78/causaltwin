"""Discovery benchmark on simulated data (methodology section 2.2)."""

from __future__ import annotations

from dataclasses import dataclass, replace

from causaltwin.discovery.evaluate import GraphEvaluation, evaluate_graph
from causaltwin.discovery.graph import DiscoveredGraph
from causaltwin.discovery.windowed import DiscoveryConfig, discover
from causaltwin.ingest import CausalFrame, from_simulation

BENCHMARK_STEPS = 4320
BENCHMARK_EVENTS = 12


def benchmark_frame(
    seed: int | None = None, n_steps: int = BENCHMARK_STEPS, n_events: int = BENCHMARK_EVENTS
) -> CausalFrame:
    """One simulated run of ``random_scenario(seed, n_steps, n_events)`` as a frame."""
    from causaltwin.config import get_settings
    from causaltwin.simulator import random_scenario, simulate

    seed = get_settings().random_seed if seed is None else seed
    scenario = random_scenario(seed, n_steps=n_steps, n_events=n_events)
    return from_simulation(simulate(scenario, seed=seed))


@dataclass(frozen=True)
class BenchmarkResult:
    graph: DiscoveredGraph
    evaluation: GraphEvaluation


def run_benchmark(
    methods: tuple[str, ...] = ("pcmciplus", "pc", "granger"),
    seed: int | None = None,
    config: DiscoveryConfig | None = None,
    frame: CausalFrame | None = None,
) -> dict[str, BenchmarkResult]:
    frame = frame or benchmark_frame(seed)
    base = config or DiscoveryConfig()
    out: dict[str, BenchmarkResult] = {}
    for method in methods:
        graph = discover(frame, replace(base, method=method))
        out[method] = BenchmarkResult(graph, evaluate_graph(graph))
    return out
