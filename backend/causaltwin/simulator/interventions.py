"""``do()`` interventions on the ground-truth SCM and their effect on outage probability."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import networkx as nx

from causaltwin.simulator.events import Scenario, get_scenario
from causaltwin.simulator.graph import mutilated_graph
from causaltwin.simulator.scm import (
    DEFAULT_PARAMS,
    Intervention,
    SCMParams,
    SimulationResult,
    simulate,
)

InterventionSpec = Mapping[str, float] | Sequence[Intervention]


def _as_interventions(spec: InterventionSpec) -> tuple[Intervention, ...]:
    if isinstance(spec, Mapping):
        return tuple(Intervention(k, float(v)) for k, v in spec.items())
    return tuple(spec)


def _resolve(scenario: Scenario | str) -> Scenario:
    return get_scenario(scenario) if isinstance(scenario, str) else scenario


def do(
    scenario: Scenario | str,
    interventions: InterventionSpec,
    seed: int | None = None,
    n_runs: int = 1,
    params: SCMParams = DEFAULT_PARAMS,
) -> SimulationResult:
    """Run ``scenario`` in the mutilated model ``do(X = x, ...)``."""
    return simulate(_resolve(scenario), seed, n_runs, _as_interventions(interventions), params)


def intervened_graph(interventions: InterventionSpec) -> nx.DiGraph:
    """Ground-truth graph with incoming edges of every intervened variable removed."""
    return mutilated_graph(iv.variable for iv in _as_interventions(interventions))


@dataclass(frozen=True)
class InterventionEffect:
    scenario: str
    interventions: tuple[Intervention, ...]
    window: tuple[int, int] | None
    n_runs: int
    seed: int
    p_outage_observed: float
    p_outage_intervened: float
    p_any_outage_observed: float
    p_any_outage_intervened: float

    @property
    def absolute_reduction(self) -> float:
        return self.p_outage_observed - self.p_outage_intervened

    @property
    def relative_reduction(self) -> float:
        if self.p_outage_observed == 0:
            return 0.0
        return self.absolute_reduction / self.p_outage_observed

    def to_dict(self) -> dict[str, object]:
        return {
            "scenario": self.scenario,
            "interventions": [iv.to_dict() for iv in self.interventions],
            "window": list(self.window) if self.window else None,
            "n_runs": self.n_runs,
            "seed": self.seed,
            "p_outage_observed": self.p_outage_observed,
            "p_outage_intervened": self.p_outage_intervened,
            "p_any_outage_observed": self.p_any_outage_observed,
            "p_any_outage_intervened": self.p_any_outage_intervened,
            "absolute_reduction": self.absolute_reduction,
            "relative_reduction": self.relative_reduction,
        }


def estimate_outage_probability(
    scenario: Scenario | str,
    interventions: InterventionSpec = (),
    seed: int | None = None,
    n_runs: int = 50,
    window: tuple[int, int] | None = None,
    params: SCMParams = DEFAULT_PARAMS,
) -> float:
    """Monte-Carlo ``P(outage | do(...))`` over ``window`` (default: scenario incident window)."""
    sc = _resolve(scenario)
    res = simulate(sc, seed, n_runs, _as_interventions(interventions), params)
    return res.outage_probability(window if window is not None else sc.incident_window)


def intervention_effect(
    scenario: Scenario | str,
    interventions: InterventionSpec,
    seed: int | None = None,
    n_runs: int = 50,
    window: tuple[int, int] | None = None,
    params: SCMParams = DEFAULT_PARAMS,
) -> InterventionEffect:
    """Compare observed vs. intervened outage probability with common random numbers."""
    sc = _resolve(scenario)
    ivs = _as_interventions(interventions)
    win = window if window is not None else sc.incident_window
    obs = simulate(sc, seed, n_runs, (), params)
    intv = simulate(sc, obs.seed, n_runs, ivs, params)
    return InterventionEffect(
        scenario=sc.name,
        interventions=ivs,
        window=win,
        n_runs=n_runs,
        seed=obs.seed,
        p_outage_observed=obs.outage_probability(win),
        p_outage_intervened=intv.outage_probability(win),
        p_any_outage_observed=obs.any_outage_probability(win),
        p_any_outage_intervened=intv.any_outage_probability(win),
    )
