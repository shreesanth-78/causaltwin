"""Discrete events (deploys, config pushes, traffic spikes) and incident scenarios."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from causaltwin.simulator.graph import EVENT_VARIABLES

DEFAULT_STEPS = 1440  # one day at one step per minute


@dataclass(frozen=True)
class Event:
    """An event of ``kind`` active on ``[start, end)`` with the given magnitude (0-1]."""

    kind: str
    start: int
    end: int
    magnitude: float = 1.0
    label: str = ""

    def __post_init__(self) -> None:
        if self.kind not in EVENT_VARIABLES:
            raise ValueError(f"Unknown event kind {self.kind!r}; expected one of {EVENT_VARIABLES}")
        if not 0 <= self.start < self.end:
            raise ValueError(f"Invalid event window [{self.start}, {self.end})")
        if not 0.0 < self.magnitude <= 1.0:
            raise ValueError(f"Event magnitude must be in (0, 1], got {self.magnitude}")

    def to_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "start": self.start,
            "end": self.end,
            "magnitude": self.magnitude,
            "label": self.label,
        }


@dataclass(frozen=True)
class Scenario:
    name: str
    events: tuple[Event, ...] = ()
    n_steps: int = DEFAULT_STEPS
    description: str = ""
    incident_window: tuple[int, int] | None = field(default=None)

    def event_series(self) -> dict[str, np.ndarray]:
        """Indicator series per event kind; overlapping events take the max magnitude."""
        series = {kind: np.zeros(self.n_steps) for kind in EVENT_VARIABLES}
        for ev in self.events:
            start, end = min(ev.start, self.n_steps), min(ev.end, self.n_steps)
            s = series[ev.kind]
            s[start:end] = np.maximum(s[start:end], ev.magnitude)
        return series


SCENARIOS: dict[str, Scenario] = {
    "baseline": Scenario("baseline", description="Normal operation, diurnal traffic only."),
    "bad_deploy": Scenario(
        "bad_deploy",
        (Event("deploy", 600, 720, 1.0, "v2.3.1 rollout with memory leak"),),
        description="A bad deploy leaks memory; GC pauses push API latency over the SLO.",
        incident_window=(600, 780),
    ),
    "config_push": Scenario(
        "config_push",
        (Event("config_push", 1100, 1160, 1.0, "cache TTL reduced 300s -> 5s"),),
        description="A config push collapses the cache hit rate and saturates the DB pool.",
        incident_window=(1100, 1180),
    ),
    "traffic_spike": Scenario(
        "traffic_spike",
        (Event("traffic_spike", 330, 375, 1.0, "campaign traffic burst at daily peak"),),
        description="A 2.5x traffic burst saturates CPU and the DB pool simultaneously.",
        incident_window=(330, 390),
    ),
    "compound": Scenario(
        "compound",
        (
            Event("traffic_spike", 900, 960, 0.6, "moderate traffic burst"),
            Event("config_push", 920, 980, 0.5, "cache TTL halved"),
        ),
        description="Two individually tolerable events combine into an outage.",
        incident_window=(900, 1000),
    ),
}


def get_scenario(name: str) -> Scenario:
    try:
        return SCENARIOS[name]
    except KeyError:
        raise KeyError(f"Unknown scenario {name!r}; available: {sorted(SCENARIOS)}") from None


def random_scenario(seed: int, n_steps: int = DEFAULT_STEPS, n_events: int = 4) -> Scenario:
    """Random mix of incidents (reproducible for a given seed), for training data."""
    rng = np.random.default_rng(seed)
    durations = {"deploy": (60, 150), "config_push": (30, 90), "traffic_spike": (20, 60)}
    events = []
    for _ in range(n_events):
        kind = str(rng.choice(EVENT_VARIABLES))
        lo, hi = durations[kind]
        duration = int(rng.integers(lo, hi + 1))
        start = int(rng.integers(0, max(1, n_steps - duration)))
        magnitude = round(float(rng.uniform(0.3, 1.0)), 2)
        events.append(Event(kind, start, start + duration, magnitude, f"random {kind}"))
    events.sort(key=lambda e: (e.start, e.kind))
    return Scenario(f"random-{seed}", tuple(events), n_steps, "Randomly generated incidents.")
