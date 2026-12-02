"""Lagged causal discovery (PCMCI+, PC, lagged regression) and graph evaluation.

See ``docs/methodology.md`` section 2.
"""

from causaltwin.discovery.baselines import granger_links, lag_embed, pc_links
from causaltwin.discovery.benchmark import (
    BENCHMARK_EVENTS,
    BENCHMARK_STEPS,
    BenchmarkResult,
    benchmark_frame,
    run_benchmark,
)
from causaltwin.discovery.constraints import edge_allowed, tigramite_link_assumptions
from causaltwin.discovery.evaluate import (
    PRF,
    ConfounderReport,
    GraphEvaluation,
    evaluate_graph,
    prf,
)
from causaltwin.discovery.graph import DiscoveredGraph, Link
from causaltwin.discovery.pcmci import lag_asymmetry, pcmciplus_links
from causaltwin.discovery.windowed import (
    METHODS,
    DiscoveryConfig,
    discover,
    orient_undirected,
)

__all__ = [
    "BENCHMARK_EVENTS",
    "BENCHMARK_STEPS",
    "METHODS",
    "PRF",
    "BenchmarkResult",
    "ConfounderReport",
    "DiscoveredGraph",
    "DiscoveryConfig",
    "GraphEvaluation",
    "Link",
    "benchmark_frame",
    "discover",
    "edge_allowed",
    "evaluate_graph",
    "granger_links",
    "lag_asymmetry",
    "lag_embed",
    "orient_undirected",
    "pc_links",
    "pcmciplus_links",
    "prf",
    "run_benchmark",
    "tigramite_link_assumptions",
]
