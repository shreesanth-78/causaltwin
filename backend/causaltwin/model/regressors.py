"""Deterministic regressors / classifiers for per-node structural equations."""

from __future__ import annotations

from typing import Literal

import numpy as np

RegressorKind = Literal["gbm", "gbm_linear", "linear"]
REGRESSORS: tuple[str, ...] = ("gbm", "gbm_linear", "linear")


def make_regressor(kind: str, seed: int):
    if kind in ("gbm", "gbm_linear"):
        from lightgbm import LGBMRegressor

        # gbm_linear fits a linear model in every leaf, so it can extrapolate beyond the
        # training range (plain trees flatten out at the largest value seen).
        return LGBMRegressor(
            linear_tree=kind == "gbm_linear",
            n_estimators=200,
            learning_rate=0.05,
            num_leaves=15,
            min_child_samples=20,
            subsample=1.0,
            colsample_bytree=1.0,
            random_state=seed,
            deterministic=True,
            force_row_wise=True,
            n_jobs=1,
            verbose=-1,
        )
    if kind == "linear":
        from sklearn.linear_model import Ridge

        return Ridge(alpha=1.0)
    raise ValueError(f"Unknown regressor {kind!r}; expected one of {REGRESSORS}")


def make_classifier(kind: str, seed: int):
    if kind in ("gbm", "gbm_linear"):
        from lightgbm import LGBMClassifier

        return LGBMClassifier(
            n_estimators=200,
            learning_rate=0.05,
            num_leaves=15,
            min_child_samples=10,
            random_state=seed,
            deterministic=True,
            force_row_wise=True,
            n_jobs=1,
            verbose=-1,
        )
    if kind == "linear":
        from sklearn.linear_model import LogisticRegression

        return LogisticRegression(max_iter=2000)
    raise ValueError(f"Unknown regressor {kind!r}; expected one of {REGRESSORS}")


class ConstantProbability:
    """Classifier stand-in for an outcome without parents (or a single class)."""

    def __init__(self, p: float) -> None:
        self.p = float(p)

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        n = len(x)
        return np.column_stack([np.full(n, 1 - self.p), np.full(n, self.p)])
