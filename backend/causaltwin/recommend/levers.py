"""Actionable levers: feasibility bounds, actions and cost (methodology section 4.1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

LeverKind = Literal["event", "continuous"]


@dataclass(frozen=True)
class Lever:
    variable: str
    kind: LeverKind
    action: str
    base_cost: float
    lower: float = 0.0
    upper: float = 0.0

    def __post_init__(self) -> None:
        if self.kind == "continuous" and not self.lower < self.upper:
            raise ValueError(f"Lever {self.variable}: lower must be < upper")
        if self.base_cost <= 0:
            raise ValueError("base_cost must be positive")

    @property
    def span(self) -> float:
        return self.upper - self.lower if self.kind == "continuous" else 1.0

    def grid(self, n: int = 6) -> list[float]:
        if self.kind == "event":
            return [0.0]
        return [float(v) for v in np.linspace(self.lower, self.upper, n)]

    def clip(self, value: float) -> float:
        if self.kind == "event":
            return 0.0
        return float(np.clip(value, self.lower, self.upper))

    def magnitude(self, value: float, current: float) -> float:
        """How far ``do(variable = value)`` moves the variable from ``current``, in [0, 1+]."""
        if self.kind == "event":
            return float(max(0.0, current - value))
        return float(abs(value - current) / self.span)

    def cost(self, value: float, current: float) -> float:
        return float(self.base_cost * (1.0 + self.magnitude(value, current)))

    def describe(self, value: float) -> str:
        if self.kind == "event":
            return self.action
        return f"{self.action} to {value:g}"


DEFAULT_LEVERS: tuple[Lever, ...] = (
    Lever("deploy", "event", "roll back the release", 1.0),
    Lever("config_push", "event", "revert the config push", 1.0),
    Lever("traffic_spike", "event", "shed the traffic burst", 3.0),
    Lever("traffic_rps", "continuous", "cap incoming traffic (req/s)", 3.0, 200.0, 600.0),
    Lever("cpu_util", "continuous", "scale out the API tier (CPU %)", 1.5, 30.0, 70.0),
    Lever("memory_util", "continuous", "restart pods / raise heap (memory %)", 1.5, 45.0, 70.0),
    Lever("gc_pause_ms", "continuous", "tune the GC (pause ms)", 2.0, 5.0, 40.0),
    Lever("cache_hit_rate", "continuous", "warm the cache (hit rate)", 1.5, 0.85, 0.95),
    Lever("db_connections", "continuous", "grow the DB pool (utilisation %)", 1.5, 30.0, 80.0),
)

LEVERS_BY_NAME: dict[str, Lever] = {lv.variable: lv for lv in DEFAULT_LEVERS}

# True root-cause lever of each built-in incident (used only for evaluation).
ROOT_CAUSES: dict[str, frozenset[str]] = {
    "bad_deploy": frozenset({"deploy"}),
    "config_push": frozenset({"config_push"}),
    "traffic_spike": frozenset({"traffic_spike"}),
    "compound": frozenset({"traffic_spike", "config_push"}),
}
