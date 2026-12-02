"""Baseline discovery methods: lag-embedded PC and lagged-regression (Granger) tests.

See ``docs/methodology.md`` section 2.4.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

import numpy as np
import pandas as pd
from scipy import stats

from causaltwin.discovery.constraints import edge_allowed
from causaltwin.discovery.graph import Link


def _lag_name(var: str, tau: int) -> str:
    return f"{var}@t-{tau}"


def lag_embed(df: pd.DataFrame, tau_max: int) -> pd.DataFrame:
    """Columns ``var@t-tau`` for tau = tau_max..0, rows aligned to t."""
    n = len(df)
    cols = {}
    for tau in range(tau_max, -1, -1):
        for var in df.columns:
            cols[_lag_name(var, tau)] = df[var].to_numpy(float)[tau_max - tau : n - tau]
    return pd.DataFrame(cols)


def pc_links(
    df: pd.DataFrame, roles: Mapping[str, str], tau_max: int = 2, alpha: float = 0.01
) -> list[Link]:
    """PC (causal-learn, Fisher-z) on the lag-embedded matrix with temporal tiers."""
    from causallearn.graph.GraphNode import GraphNode
    from causallearn.utils.PCUtils.BackgroundKnowledge import BackgroundKnowledge

    emb = lag_embed(df, tau_max)
    names = list(emb.columns)
    bk = BackgroundKnowledge()
    for name in names:
        tau = int(name.rsplit("@t-", 1)[1])
        bk.add_node_to_tier(GraphNode(name), tau_max - tau)
    for var, role in roles.items():
        if var not in df.columns:
            continue
        esc = re.escape(var)
        if role == "event":
            bk.add_forbidden_by_pattern(rf"^(?!{esc}@).*$", rf"^{esc}@t-\d+$")
        elif role == "outcome":
            bk.add_forbidden_by_pattern(rf"^{esc}@t-\d+$", rf"^(?!{esc}@).*$")
    data = emb.to_numpy()
    try:
        cg = _pc(data, alpha, names, bk)
    except ValueError:
        # Piecewise-constant event columns can make a short window's correlation matrix
        # singular; retry with negligible, seeded jitter.
        from causaltwin.config import get_settings

        rng = np.random.default_rng(get_settings().random_seed)
        cg = _pc(data + 1e-6 * rng.standard_normal(data.shape), alpha, names, bk)

    g = cg.G.graph  # g[j, i] == 1 and g[i, j] == -1  <=>  i -> j
    links: list[Link] = []
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            if i == j or g[i, j] == 0:
                continue
            src, s_tau = a.rsplit("@t-", 1)
            dst, d_tau = b.rsplit("@t-", 1)
            s_tau, d_tau = int(s_tau), int(d_tau)
            if d_tau != 0 or s_tau < d_tau:
                continue  # only edges into the present
            if g[j, i] == 1 and g[i, j] == -1:
                if edge_allowed(src, dst, roles):
                    links.append(Link(src, dst, s_tau, "directed"))
            elif g[i, j] == -1 and g[j, i] == -1 and s_tau == 0 and i < j:
                links.append(Link(src, dst, 0, "undirected"))
    return links


def _pc(data: np.ndarray, alpha: float, names: list[str], bk):
    from causallearn.search.ConstraintBased.PC import pc

    return pc(
        data,
        alpha=alpha,
        stable=True,
        show_progress=False,
        node_names=names,
        background_knowledge=bk,
    )


def granger_links(
    df: pd.DataFrame, roles: Mapping[str, str], tau_max: int = 2, alpha: float = 0.01
) -> list[Link]:
    """For each target, F-test every candidate's lags 1..tau_max in a joint OLS model."""
    names = list(df.columns)
    x = df.to_numpy(float)
    n = len(x) - tau_max
    lagged = np.column_stack(
        [
            x[tau_max - tau : len(x) - tau, k]
            for k in range(len(names))
            for tau in range(1, tau_max + 1)
        ]
    )
    design = np.column_stack([np.ones(n), lagged])

    def rss(mat: np.ndarray, y: np.ndarray) -> float:
        beta = np.linalg.lstsq(mat, y, rcond=None)[0]
        resid = y - mat @ beta
        return float(resid @ resid)

    links: list[Link] = []
    for j, target in enumerate(names):
        if roles.get(target) == "event":
            continue
        y = x[tau_max:, j]
        rss_full = rss(design, y)
        df_resid = n - design.shape[1]
        candidates = [i for i, s in enumerate(names) if i != j and edge_allowed(s, target, roles)]
        threshold = alpha / max(1, len(candidates))
        beta_full = np.linalg.lstsq(design, y, rcond=None)[0]
        for i in candidates:
            cols = [1 + i * tau_max + (tau - 1) for tau in range(1, tau_max + 1)]
            keep = [c for c in range(design.shape[1]) if c not in cols]
            rss_r = rss(design[:, keep], y)
            if rss_full <= 0:
                continue
            f = ((rss_r - rss_full) / tau_max) / (rss_full / df_resid)
            p = float(stats.f.sf(f, tau_max, df_resid))
            if p < threshold:
                coefs = beta_full[cols]
                best = int(np.argmax(np.abs(coefs)))
                links.append(Link(names[i], target, best + 1, "directed", float(coefs[best]), p))
    return links
