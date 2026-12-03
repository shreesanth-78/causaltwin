"""Structural equations of the ground-truth SCM and the vectorised simulator.

See ``docs/methodology.md`` section 1.4. Runs are simulated in a batch (one array lane per
Monte-Carlo run). Each run ``i`` draws its noise from ``SeedSequence(seed).spawn(n)[i]``, so a
run's trajectory depends only on ``(seed, i, scenario, interventions)`` -- not on how many
other runs are in the batch.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

from causaltwin.simulator.events import Event, Scenario
from causaltwin.simulator.graph import EVENT_VARIABLES, VARIABLE_NAMES, evaluation_order

NOISY_VARIABLES: tuple[str, ...] = (
    "traffic_rps",
    "cpu_util",
    "memory_util",
    "gc_pause_ms",
    "cache_hit_rate",
    "db_connections",
    "db_latency_ms",
    "api_latency_ms",
    "error_rate",
)

# Steady state used for lagged values at t = -1.
INITIAL_STATE: dict[str, float] = {
    "cpu_util": 42.0,
    "memory_util": 45.0,
    "gc_pause_ms": 5.0,
    "cache_hit_rate": 0.92,
    "db_connections": 37.0,
    "db_latency_ms": 8.0,
    "traffic_rps": 400.0,
    "api_latency_ms": 63.0,
    "error_rate": 0.002,
    "outage": 0.0,
    "traffic_spike": 0.0,
    "deploy": 0.0,
    "config_push": 0.0,
}


@dataclass(frozen=True)
class SCMParams:
    """Coefficients of the structural equations (defaults = documented ground truth)."""

    day_minutes: int = 1440
    # traffic_rps
    traffic_base: float = 400.0
    traffic_diurnal_amp: float = 0.3
    traffic_spike_gain: float = 1.5
    # cpu_util
    cpu_ar: float = 0.6
    cpu_intercept: float = 10.0
    cpu_per_rps: float = 0.08
    cpu_deploy: float = 30.0
    # memory_util
    mem_deploy_leak: float = 1.2
    mem_reversion: float = 0.02
    mem_baseline: float = 45.0
    # gc_pause_ms
    gc_base: float = 5.0
    gc_threshold: float = 60.0
    gc_coef: float = 0.4
    # cache_hit_rate
    cache_base: float = 0.92
    cache_config: float = 0.40
    cache_per_rps: float = 0.00005
    # db_connections
    db_ar: float = 0.5
    db_intercept: float = 15.0
    db_per_miss: float = 0.7
    # Optional dependency cpu_util -> db_connections (0 = absent; used by regime shifts).
    db_per_cpu: float = 0.0
    # db_latency_ms
    dblat_base: float = 5.0
    dblat_coef: float = 200.0
    # api_latency_ms
    api_base: float = 40.0
    api_per_rps: float = 0.02
    api_cpu_threshold: float = 70.0
    api_per_cpu: float = 4.0
    api_per_dblat: float = 1.2
    # error_rate
    err_base: float = 0.002
    err_latency_threshold: float = 200.0
    err_per_ms: float = 0.0001
    err_pool_threshold: float = 90.0
    err_per_pool: float = 0.015
    # outage rule
    outage_error_rate: float = 0.05
    outage_latency_ms: float = 500.0
    # noise scales (sigma_X)
    noise: Mapping[str, float] = field(
        default_factory=lambda: {
            "traffic_rps": 20.0,
            "cpu_util": 2.0,
            "memory_util": 0.3,
            "gc_pause_ms": 1.0,
            "cache_hit_rate": 0.01,
            "db_connections": 2.0,
            "db_latency_ms": 1.0,
            "api_latency_ms": 5.0,
            "error_rate": 0.001,
        }
    )


DEFAULT_PARAMS = SCMParams()


@dataclass(frozen=True)
class Intervention:
    """``do(variable = value)`` on the window ``[start, end)`` (``None`` = open-ended)."""

    variable: str
    value: float
    start: int | None = None
    end: int | None = None

    def __post_init__(self) -> None:
        if self.variable not in VARIABLE_NAMES:
            raise KeyError(f"Unknown variable {self.variable!r}")
        if self.start is not None and self.end is not None and self.start >= self.end:
            raise ValueError(f"Invalid intervention window [{self.start}, {self.end})")

    def active(self, t: int) -> bool:
        return (self.start is None or t >= self.start) and (self.end is None or t < self.end)

    def to_dict(self) -> dict[str, object]:
        return {
            "variable": self.variable,
            "value": self.value,
            "start": self.start,
            "end": self.end,
        }


def _clip(x: np.ndarray, lo: float, hi: float = np.inf) -> np.ndarray:
    return np.clip(x, lo, hi)


# Physical range of every variable: events are magnitudes in [0, 1], the outage is 0/1, and
# metrics use the same bounds the equations below clip to.
DOMAINS: dict[str, tuple[float, float]] = {
    "traffic_spike": (0.0, 1.0),
    "deploy": (0.0, 1.0),
    "config_push": (0.0, 1.0),
    "traffic_rps": (0.0, np.inf),
    "cpu_util": (0.0, 100.0),
    "memory_util": (0.0, 100.0),
    "gc_pause_ms": (0.0, np.inf),
    "cache_hit_rate": (0.0, 1.0),
    "db_connections": (0.0, 100.0),
    "db_latency_ms": (0.0, np.inf),
    "api_latency_ms": (0.0, np.inf),
    "error_rate": (0.0, 1.0),
    "outage": (0.0, 1.0),
}


def _equation(
    name: str,
    t: int,
    cur: dict[str, np.ndarray],
    prev: dict[str, np.ndarray],
    u: dict[str, np.ndarray],
    p: SCMParams,
) -> np.ndarray:
    """Structural equation of ``name`` at time ``t`` (events handled by the caller)."""
    s = p.noise
    if name == "traffic_rps":
        diurnal = 1.0 + p.traffic_diurnal_amp * np.sin(2.0 * np.pi * t / p.day_minutes)
        rps = p.traffic_base * diurnal * (1.0 + p.traffic_spike_gain * cur["traffic_spike"])
        return _clip(rps + s["traffic_rps"] * u["traffic_rps"], 0.0)
    if name == "cpu_util":
        target = p.cpu_intercept + p.cpu_per_rps * cur["traffic_rps"] + p.cpu_deploy * cur["deploy"]
        val = p.cpu_ar * prev["cpu_util"] + (1.0 - p.cpu_ar) * target
        return _clip(val + s["cpu_util"] * u["cpu_util"], 0.0, 100.0)
    if name == "memory_util":
        m = prev["memory_util"]
        val = m + p.mem_deploy_leak * cur["deploy"] - p.mem_reversion * (m - p.mem_baseline)
        return _clip(val + s["memory_util"] * u["memory_util"], 0.0, 100.0)
    if name == "gc_pause_ms":
        excess = np.maximum(0.0, prev["memory_util"] - p.gc_threshold)
        return _clip(p.gc_base + p.gc_coef * excess**2 + s["gc_pause_ms"] * u["gc_pause_ms"], 0.0)
    if name == "cache_hit_rate":
        val = (
            p.cache_base
            - p.cache_config * cur["config_push"]
            - p.cache_per_rps * (cur["traffic_rps"] - p.traffic_base)
        )
        return _clip(val + s["cache_hit_rate"] * u["cache_hit_rate"], 0.0, 1.0)
    if name == "db_connections":
        misses = cur["traffic_rps"] * (1.0 - cur["cache_hit_rate"])
        target = p.db_intercept + p.db_per_miss * misses
        if p.db_per_cpu:
            target = target + p.db_per_cpu * cur["cpu_util"]
        val = p.db_ar * prev["db_connections"] + (1.0 - p.db_ar) * target
        return _clip(val + s["db_connections"] * u["db_connections"], 0.0, 100.0)
    if name == "db_latency_ms":
        val = p.dblat_base + p.dblat_coef * (prev["db_connections"] / 100.0) ** 4
        return _clip(val + s["db_latency_ms"] * u["db_latency_ms"], 0.0)
    if name == "api_latency_ms":
        val = (
            p.api_base
            + p.api_per_rps * cur["traffic_rps"]
            + p.api_per_cpu * np.maximum(0.0, cur["cpu_util"] - p.api_cpu_threshold)
            + cur["gc_pause_ms"]
            + p.api_per_dblat * prev["db_latency_ms"]
        )
        return _clip(val + s["api_latency_ms"] * u["api_latency_ms"], 0.0)
    if name == "error_rate":
        val = (
            p.err_base
            + p.err_per_ms * np.maximum(0.0, cur["api_latency_ms"] - p.err_latency_threshold)
            + p.err_per_pool * np.maximum(0.0, cur["db_connections"] - p.err_pool_threshold)
        )
        return _clip(val + s["error_rate"] * u["error_rate"], 0.0, 1.0)
    if name == "outage":
        breach = (cur["error_rate"] > p.outage_error_rate) | (
            cur["api_latency_ms"] > p.outage_latency_ms
        )
        return breach.astype(float)
    raise KeyError(f"No structural equation for {name!r}")


def draw_noise(seed: int, n_runs: int, n_steps: int) -> np.ndarray:
    """Standard-normal noise, shape ``(n_runs, n_steps, len(NOISY_VARIABLES))``."""
    children = np.random.SeedSequence(seed).spawn(n_runs)
    return np.stack(
        [
            np.random.default_rng(c).standard_normal((n_steps, len(NOISY_VARIABLES)))
            for c in children
        ]
    )


@dataclass
class SimulationResult:
    scenario: Scenario
    seed: int
    interventions: tuple[Intervention, ...]
    data: dict[str, np.ndarray]  # variable -> (n_runs, n_steps)

    @property
    def n_runs(self) -> int:
        return next(iter(self.data.values())).shape[0]

    @property
    def n_steps(self) -> int:
        return next(iter(self.data.values())).shape[1]

    @property
    def events(self) -> tuple[Event, ...]:
        return self.scenario.events

    def event_log(self) -> pd.DataFrame:
        return pd.DataFrame(
            [e.to_dict() for e in self.events],
            columns=["kind", "start", "end", "magnitude", "label"],
        )

    def to_frame(self, run: int = 0) -> pd.DataFrame:
        """Time series of one run: one row per minute, one column per variable."""
        df = pd.DataFrame({name: self.data[name][run] for name in VARIABLE_NAMES})
        df.index.name = "minute"
        df["outage"] = df["outage"].astype(int)
        return df

    def _window(self, window: tuple[int, int] | None) -> slice:
        if window is None:
            return slice(0, self.n_steps)
        return slice(window[0], window[1])

    def outage_probability(self, window: tuple[int, int] | None = None) -> float:
        """Fraction of outage minutes in ``window``, averaged over runs."""
        return float(self.data["outage"][:, self._window(window)].mean())

    def any_outage_probability(self, window: tuple[int, int] | None = None) -> float:
        """Fraction of runs with at least one outage minute in ``window``."""
        return float(self.data["outage"][:, self._window(window)].max(axis=1).mean())


def simulate(
    scenario: Scenario,
    seed: int | None = None,
    n_runs: int = 1,
    interventions: Mapping[str, float] | list[Intervention] | tuple[Intervention, ...] = (),
    params: SCMParams = DEFAULT_PARAMS,
    regimes: Sequence[tuple[int, SCMParams]] = (),
) -> SimulationResult:
    """Simulate ``scenario`` under optional ``do()`` interventions.

    ``interventions`` is either ``{"var": value}`` (whole horizon) or a list of
    :class:`Intervention`. An intervened variable ignores its structural equation -- all
    incoming edges, its own lag and its noise -- while it is active.

    ``regimes`` switches the structural equations mid-run: ``[(T, params_B), ...]`` uses
    ``params_B`` from step ``T`` on (methodology 5.4). The noise is unchanged.
    """
    switches = sorted(regimes, key=lambda r: r[0])
    if any(t < 0 for t, _ in switches):
        raise ValueError("Regime switch times must be >= 0")
    if seed is None:
        from causaltwin.config import get_settings

        seed = get_settings().random_seed
    if n_runs < 1:
        raise ValueError("n_runs must be >= 1")
    if isinstance(interventions, Mapping):
        ivs = tuple(Intervention(k, float(v)) for k, v in interventions.items())
    else:
        ivs = tuple(interventions)
    by_var: dict[str, list[Intervention]] = {}
    for iv in ivs:
        by_var.setdefault(iv.variable, []).append(iv)

    n = scenario.n_steps
    noise = draw_noise(seed, n_runs, n)
    events = scenario.event_series()
    order = evaluation_order()
    data = {name: np.empty((n_runs, n)) for name in VARIABLE_NAMES}
    prev = {name: np.full(n_runs, INITIAL_STATE[name]) for name in VARIABLE_NAMES}

    current = params
    pending = list(switches)
    for t in range(n):
        while pending and pending[0][0] <= t:
            current = pending.pop(0)[1]
        u = {name: noise[:, t, i] for i, name in enumerate(NOISY_VARIABLES)}
        cur: dict[str, np.ndarray] = {}
        for name in order:
            active = [iv for iv in by_var.get(name, ()) if iv.active(t)]
            if active:
                cur[name] = np.full(n_runs, active[-1].value)
            elif name in EVENT_VARIABLES:
                cur[name] = np.full(n_runs, events[name][t])
            else:
                cur[name] = _equation(name, t, cur, prev, u, current)
            data[name][:, t] = cur[name]
        prev = cur

    return SimulationResult(scenario, seed, ivs, data)


# --- regime shifts and parameter-dependent ground truth -------------------------------

# Coefficient that carries each removable edge: the edge exists iff the coefficient != 0.
EDGE_COEFFICIENTS: dict[tuple[str, str, int], str] = {
    ("traffic_spike", "traffic_rps", 0): "traffic_spike_gain",
    ("traffic_rps", "cpu_util", 0): "cpu_per_rps",
    ("traffic_rps", "cache_hit_rate", 0): "cache_per_rps",
    ("traffic_rps", "db_connections", 0): "db_per_miss",
    ("traffic_rps", "api_latency_ms", 0): "api_per_rps",
    ("deploy", "cpu_util", 0): "cpu_deploy",
    ("deploy", "memory_util", 0): "mem_deploy_leak",
    ("config_push", "cache_hit_rate", 0): "cache_config",
    ("cpu_util", "api_latency_ms", 0): "api_per_cpu",
    ("memory_util", "gc_pause_ms", 1): "gc_coef",
    ("cache_hit_rate", "db_connections", 0): "db_per_miss",
    ("db_connections", "db_latency_ms", 1): "dblat_coef",
    ("db_connections", "error_rate", 0): "err_per_pool",
    ("db_latency_ms", "api_latency_ms", 1): "api_per_dblat",
    ("api_latency_ms", "error_rate", 0): "err_per_ms",
}
# Edges that are absent by default and appear when their coefficient is non-zero.
OPTIONAL_EDGES: dict[tuple[str, str, int], str] = {
    ("cpu_util", "db_connections", 0): "db_per_cpu",
}


def truth_edges(params: SCMParams = DEFAULT_PARAMS) -> tuple[tuple[str, str, int], ...]:
    """Effective ground-truth edges ``(parent, child, lag)`` under ``params``."""
    from causaltwin.simulator.graph import EDGES

    kept = [e for e in EDGES if getattr(params, EDGE_COEFFICIENTS.get(e, ""), 1.0) != 0]
    added = [e for e, coef in OPTIONAL_EDGES.items() if getattr(params, coef) != 0]
    return tuple(kept + added)


REGIME_SHIFTS: dict[str, SCMParams] = {
    # The TTL config no longer matters (cache bypass) and a CPU-bound DB driver holds
    # connections longer: removes config_push -> cache_hit_rate, adds cpu_util ->
    # db_connections.
    "cache_bypass_cpu_db": replace(DEFAULT_PARAMS, cache_config=0.0, db_per_cpu=0.4),
}
