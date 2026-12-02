"""Background knowledge derived from column roles (methodology section 2.3, item 1).

* Events are exogenous: nothing points into an event (at any lag) except its own past.
* The outcome is a sink: it points into nothing except its own future.
* Time only flows forward (implicit in lagged representations).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

Role = str  # "metric" | "event" | "outcome"


def edge_allowed(source: str, target: str, roles: Mapping[str, Role]) -> bool:
    """Whether ``source -> target`` is permitted between two *different* variables."""
    if source == target:
        return True
    if roles.get(target) == "event":
        return False
    if roles.get(source) == "outcome":
        return False
    return True


def tigramite_link_assumptions(
    variables: Sequence[str], roles: Mapping[str, Role], tau_min: int, tau_max: int
) -> dict[int, dict[tuple[int, int], str]]:
    """``link_assumptions`` for PCMCI / PCMCI+ encoding the role constraints."""
    assumptions: dict[int, dict[tuple[int, int], str]] = {j: {} for j in range(len(variables))}
    for j, target in enumerate(variables):
        for i, source in enumerate(variables):
            for tau in range(tau_min, tau_max + 1):
                if tau == 0:
                    if i == j:
                        continue
                    fwd = edge_allowed(source, target, roles)
                    back = edge_allowed(target, source, roles)
                    if fwd and back:
                        assumptions[j][(i, 0)] = "o?o"
                    elif fwd:
                        assumptions[j][(i, 0)] = "-?>"
                    elif back:
                        assumptions[j][(i, 0)] = "<?-"
                elif edge_allowed(source, target, roles):
                    assumptions[j][(i, -tau)] = "-?>"
    return assumptions
