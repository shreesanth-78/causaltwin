"""Ground-truth causal graph of the simulated microservices cluster.

See ``docs/methodology.md`` section 1.3. Edges are ``(parent, child, lag)`` where lag 0 is a
contemporaneous effect and lag 1 means the parent's value at ``t-1`` drives the child at ``t``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

import networkx as nx

VariableKind = Literal["event", "continuous", "binary"]


@dataclass(frozen=True)
class Variable:
    name: str
    kind: VariableKind
    unit: str
    lower: float
    upper: float
    description: str


VARIABLES: tuple[Variable, ...] = (
    Variable("traffic_spike", "event", "magnitude", 0.0, 1.0, "Traffic burst active"),
    Variable("deploy", "event", "magnitude", 0.0, 1.0, "Bad-deploy regression active"),
    Variable("config_push", "event", "magnitude", 0.0, 1.0, "Bad cache config active"),
    Variable("traffic_rps", "continuous", "req/s", 0.0, float("inf"), "Incoming request rate"),
    Variable("cpu_util", "continuous", "%", 0.0, 100.0, "API tier CPU utilisation"),
    Variable("memory_util", "continuous", "%", 0.0, 100.0, "API tier heap utilisation"),
    Variable("gc_pause_ms", "continuous", "ms", 0.0, float("inf"), "GC pause per request"),
    Variable("cache_hit_rate", "continuous", "ratio", 0.0, 1.0, "Cache hit ratio"),
    Variable("db_connections", "continuous", "%", 0.0, 100.0, "DB pool utilisation"),
    Variable("db_latency_ms", "continuous", "ms", 0.0, float("inf"), "DB query latency"),
    Variable("api_latency_ms", "continuous", "ms", 0.0, float("inf"), "API p95 latency"),
    Variable("error_rate", "continuous", "ratio", 0.0, 1.0, "Fraction of failing requests"),
    Variable("outage", "binary", "flag", 0.0, 1.0, "SLO breach"),
)

VARIABLE_NAMES: tuple[str, ...] = tuple(v.name for v in VARIABLES)
EVENT_VARIABLES: tuple[str, ...] = tuple(v.name for v in VARIABLES if v.kind == "event")
CONFOUNDERS: tuple[str, ...] = ("traffic_rps",)
OUTCOME = "outage"

# (parent, child, lag) -- cross-variable edges.
EDGES: tuple[tuple[str, str, int], ...] = (
    ("traffic_spike", "traffic_rps", 0),
    ("traffic_rps", "cpu_util", 0),
    ("traffic_rps", "cache_hit_rate", 0),
    ("traffic_rps", "db_connections", 0),
    ("traffic_rps", "api_latency_ms", 0),
    ("deploy", "cpu_util", 0),
    ("deploy", "memory_util", 0),
    ("config_push", "cache_hit_rate", 0),
    ("cpu_util", "api_latency_ms", 0),
    ("memory_util", "gc_pause_ms", 1),
    ("gc_pause_ms", "api_latency_ms", 0),
    ("cache_hit_rate", "db_connections", 0),
    ("db_connections", "db_latency_ms", 1),
    ("db_connections", "error_rate", 0),
    ("db_latency_ms", "api_latency_ms", 1),
    ("api_latency_ms", "error_rate", 0),
    ("api_latency_ms", "outage", 0),
    ("error_rate", "outage", 0),
)

# Variables whose own value at t-1 enters their equation.
SELF_LAGS: tuple[str, ...] = ("cpu_util", "memory_util", "db_connections")


def _validate(names: Iterable[str]) -> None:
    unknown = set(names) - set(VARIABLE_NAMES)
    if unknown:
        raise KeyError(f"Unknown variable(s): {sorted(unknown)}")


def ground_truth_graph() -> nx.DiGraph:
    """Summary DAG: one node per variable, edge attribute ``lags`` = sorted list of lags."""
    g = nx.DiGraph()
    for v in VARIABLES:
        g.add_node(v.name, kind=v.kind, unit=v.unit, description=v.description)
    for parent, child, lag in EDGES:
        if g.has_edge(parent, child):
            g[parent][child]["lags"] = sorted({*g[parent][child]["lags"], lag})
        else:
            g.add_edge(parent, child, lags=[lag])
    for name in SELF_LAGS:
        g.nodes[name]["self_lag"] = True
    return g


def contemporaneous_graph() -> nx.DiGraph:
    """Lag-0 edges only; its topological order is the within-step evaluation order."""
    g = nx.DiGraph()
    g.add_nodes_from(VARIABLE_NAMES)
    g.add_edges_from((p, c) for p, c, lag in EDGES if lag == 0)
    return g


def evaluation_order() -> list[str]:
    """Deterministic topological order (ties broken by declaration order)."""
    g = contemporaneous_graph()
    rank = {n: i for i, n in enumerate(VARIABLE_NAMES)}
    return list(nx.lexicographical_topological_sort(g, key=lambda n: rank[n]))


def parents(variable: str) -> list[tuple[str, int]]:
    """Cross-variable parents of ``variable`` as ``(parent, lag)`` pairs."""
    _validate([variable])
    return [(p, lag) for p, c, lag in EDGES if c == variable]


def descendants(variable: str) -> set[str]:
    _validate([variable])
    return set(nx.descendants(ground_truth_graph(), variable))


def ancestors(variable: str) -> set[str]:
    _validate([variable])
    return set(nx.ancestors(ground_truth_graph(), variable))


def mutilated_graph(intervened: Iterable[str]) -> nx.DiGraph:
    """Graph under ``do()``: every incoming edge of an intervened variable is removed."""
    intervened = list(intervened)
    _validate(intervened)
    g = ground_truth_graph()
    for name in intervened:
        g.remove_edges_from(list(g.in_edges(name)))
        g.nodes[name]["intervened"] = True
        g.nodes[name]["self_lag"] = False
    return g
