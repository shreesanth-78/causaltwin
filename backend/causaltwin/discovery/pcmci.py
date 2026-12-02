"""PCMCI+ (tigramite) on a single window."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd

from causaltwin.discovery.constraints import tigramite_link_assumptions
from causaltwin.discovery.graph import Link


def pcmciplus_links(
    df: pd.DataFrame,
    roles: Mapping[str, str],
    tau_max: int = 2,
    pc_alpha: float = 0.01,
    ci_test: str = "parcorr",
) -> list[Link]:
    """Run PCMCI+ on ``df`` (columns = variables, rows = time).

    ``ci_test`` is ``"parcorr"`` (linear partial correlation) or ``"robust_parcorr"``
    (partial correlation after a rank transform to normal marginals; catches monotone
    nonlinear effects such as thresholds).

    Contemporaneous links that PCMCI+ leaves unoriented (``o-o``) or conflicting (``x-x``)
    are returned as undirected links.
    """
    from tigramite import data_processing as pp
    from tigramite.independence_tests.parcorr import ParCorr
    from tigramite.independence_tests.robust_parcorr import RobustParCorr
    from tigramite.pcmci import PCMCI

    tests = {"parcorr": ParCorr, "robust_parcorr": RobustParCorr}
    if ci_test not in tests:
        raise ValueError(f"Unknown ci_test {ci_test!r}; expected one of {sorted(tests)}")

    names = list(df.columns)
    dataframe = pp.DataFrame(df.to_numpy(dtype=float), var_names=names)
    pcmci = PCMCI(
        dataframe=dataframe, cond_ind_test=tests[ci_test](significance="analytic"), verbosity=0
    )
    assumptions = tigramite_link_assumptions(names, roles, 0, tau_max)
    res = pcmci.run_pcmciplus(
        tau_min=0, tau_max=tau_max, pc_alpha=pc_alpha, link_assumptions=assumptions
    )
    graph, val, pval = res["graph"], res["val_matrix"], res["p_matrix"]

    links: list[Link] = []
    n = len(names)
    for i in range(n):
        for j in range(n):
            for tau in range(tau_max + 1):
                mark = graph[i, j, tau]
                if not mark:
                    continue
                strength, p = float(val[i, j, tau]), float(pval[i, j, tau])
                if tau > 0:
                    if mark == "-->":
                        links.append(Link(names[i], names[j], tau, "directed", strength, p))
                elif mark == "-->":
                    links.append(Link(names[i], names[j], 0, "directed", strength, p))
                elif mark in ("o-o", "x-x") and i < j:
                    links.append(Link(names[i], names[j], 0, "undirected", strength, p))
    return links


def lag_asymmetry(df: pd.DataFrame, x: str, y: str) -> float:
    """``|rho(X[t-1], Y[t] | Y[t-1])| - |rho(Y[t-1], X[t] | X[t-1])|``; > 0 favours X -> Y."""

    def pcorr(a: np.ndarray, b: np.ndarray, z: np.ndarray) -> float:
        zz = np.column_stack([np.ones_like(z), z])
        ra = a - zz @ np.linalg.lstsq(zz, a, rcond=None)[0]
        rb = b - zz @ np.linalg.lstsq(zz, b, rcond=None)[0]
        denom = np.sqrt((ra @ ra) * (rb @ rb))
        return float(ra @ rb / denom) if denom > 0 else 0.0

    xv, yv = df[x].to_numpy(float), df[y].to_numpy(float)
    xy = abs(pcorr(xv[:-1], yv[1:], yv[:-1]))
    yx = abs(pcorr(yv[:-1], xv[1:], xv[:-1]))
    return xy - yx
