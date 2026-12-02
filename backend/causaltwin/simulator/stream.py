"""Step-wise simulator for the live twin (methodology section 6.1).

Same structural equations as :func:`causaltwin.simulator.simulate`, advanced one minute per
:meth:`StreamingSimulator.step`, with events, regime switches and interventions that can be
added while it runs. ``fork(seed)`` copies the full state with a new noise stream for
ground-truth "what would happen" runs.
"""

from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass, field

import numpy as np

from causaltwin.simulator.events import Event
from causaltwin.simulator.graph import EVENT_VARIABLES, VARIABLE_NAMES, evaluation_order
from causaltwin.simulator.scm import (
    DEFAULT_PARAMS,
    INITIAL_STATE,
    NOISY_VARIABLES,
    Intervention,
    SCMParams,
    _equation,
)

_ORDER = evaluation_order()


@dataclass
class RegimeChange:
    time: int
    name: str | None  # None = base regime
    params: SCMParams = field(repr=False, default=DEFAULT_PARAMS)

    def to_dict(self) -> dict[str, object]:
        return {"time": self.time, "name": self.name}


class StreamingSimulator:
    """One run of the ground-truth SCM, advanced step by step."""

    def __init__(self, seed: int, params: SCMParams = DEFAULT_PARAMS) -> None:
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.t = 0
        self.params = params
        self.regime: str | None = None
        self.regimes: list[RegimeChange] = []
        self.events: list[Event] = []
        self.interventions: list[Intervention] = []
        self.prev = {name: np.array([INITIAL_STATE[name]]) for name in VARIABLE_NAMES}

    # --- control -------------------------------------------------------------------------

    def add_event(self, event: Event) -> Event:
        if event.end <= self.t:
            raise ValueError("Event would end in the past")
        self.events.append(event)
        return event

    def set_regime(self, name: str | None, params: SCMParams, at: int | None = None) -> None:
        """Switch the structural equations from step ``at`` (default: now) on."""
        at = self.t if at is None else at
        if at < self.t:
            raise ValueError("Cannot change the regime in the past")
        self.regimes.append(RegimeChange(at, name, params))
        self.regimes.sort(key=lambda r: r.time)

    def add_interventions(self, interventions: Iterable[Intervention]) -> None:
        self.interventions.extend(interventions)

    def active_events(self, t: int | None = None) -> list[Event]:
        t = self.t if t is None else t
        return [e for e in self.events if e.start <= t < e.end]

    # --- stepping ------------------------------------------------------------------------

    def _event_value(self, kind: str, t: int) -> float:
        values = [e.magnitude for e in self.events if e.kind == kind and e.start <= t < e.end]
        return max(values, default=0.0)

    def step(self) -> dict[str, float]:
        """Advance one minute; returns the row for the minute just simulated."""
        t = self.t
        for change in [r for r in self.regimes if r.time == t]:
            self.params, self.regime = change.params, change.name
        noise = self.rng.standard_normal(len(NOISY_VARIABLES))
        u = {name: noise[i : i + 1] for i, name in enumerate(NOISY_VARIABLES)}
        cur: dict[str, np.ndarray] = {}
        for name in _ORDER:
            forced = [iv for iv in self.interventions if iv.variable == name and iv.active(t)]
            if forced:
                cur[name] = np.array([forced[-1].value])
            elif name in EVENT_VARIABLES:
                cur[name] = np.array([self._event_value(name, t)])
            else:
                cur[name] = _equation(name, t, cur, self.prev, u, self.params)
        self.prev = cur
        self.t = t + 1
        return {"minute": t, **{name: float(cur[name][0]) for name in VARIABLE_NAMES}}

    def run(self, n: int) -> list[dict[str, float]]:
        if n < 0:
            raise ValueError("n must be >= 0")
        return [self.step() for _ in range(n)]

    # --- forks ---------------------------------------------------------------------------

    def fork(self, seed: int) -> StreamingSimulator:
        """Independent copy of the current state with a fresh noise stream."""
        twin = copy.deepcopy(self)
        twin.rng = np.random.default_rng(seed)
        return twin


def outage_probability_forks(
    sim: StreamingSimulator,
    horizon: int,
    interventions: Iterable[Intervention] = (),
    seeds: Iterable[int] = (),
) -> tuple[float, list[list[dict[str, float]]]]:
    """Fraction of outage minutes over ``horizon`` steps, averaged over forks of ``sim``."""
    ivs = list(interventions)
    runs = []
    for s in seeds:
        twin = sim.fork(s)
        twin.add_interventions(ivs)
        runs.append(twin.run(horizon))
    if not runs:
        raise ValueError("Need at least one fork seed")
    p = float(np.mean([[row["outage"] for row in run] for run in runs]))
    return p, runs
