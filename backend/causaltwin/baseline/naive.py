"""Naive predictive baseline: XGBoost outage classifier + SHAP "fix the top feature"
(methodology section 4.3). It never simulates an intervention."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from causaltwin.ingest import CausalFrame
from causaltwin.recommend.levers import DEFAULT_LEVERS, Lever
from causaltwin.recommend.optimizer import (
    DEFAULT_TARGET,
    Recommendation,
    current_levels,
    make_candidate,
)


@dataclass
class NaiveBaseline:
    features: tuple[str, ...]
    outcome: str
    classifier: object
    healthy: dict[str, float]
    seed: int

    @classmethod
    def fit(cls, frame: CausalFrame, seed: int | None = None) -> NaiveBaseline:
        """Fit ``outcome[t] ~ all other variables at t`` with a deterministic XGBoost."""
        from xgboost import XGBClassifier

        if frame.outcome is None:
            raise ValueError("Frame has no outcome column")
        if seed is None:
            from causaltwin.config import get_settings

            seed = get_settings().random_seed
        features = tuple(c for c in frame.columns if c != frame.outcome)
        x = frame.data[list(features)].to_numpy(float)
        y = (frame.data[frame.outcome].to_numpy(float) > 0.5).astype(int)
        if y.min() == y.max():
            raise ValueError("Training data needs both outage and non-outage minutes")
        clf = XGBClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.1,
            subsample=1.0,
            colsample_bytree=1.0,
            random_state=seed,
            n_jobs=1,
            tree_method="hist",
            eval_metric="logloss",
        )
        clf.fit(x, y)
        normal = frame.data.loc[y == 0, list(features)]
        healthy = {f: float(normal[f].median()) for f in features}
        return cls(features, frame.outcome, clf, healthy, seed)

    def predict_proba(self, data: pd.DataFrame) -> np.ndarray:
        return self.classifier.predict_proba(data[list(self.features)].to_numpy(float))[:, 1]

    def shap_ranking(self, data: pd.DataFrame) -> list[tuple[str, float]]:
        """Features ranked by mean |SHAP value| on ``data``."""
        import shap

        x = data[list(self.features)].to_numpy(float)
        values = shap.TreeExplainer(self.classifier).shap_values(x)
        if isinstance(values, list):  # older shap: one array per class
            values = values[1]
        importance = np.abs(np.asarray(values)).mean(axis=0)
        ranked = sorted(zip(self.features, importance, strict=True), key=lambda p: -p[1])
        return [(f, float(v)) for f, v in ranked]

    def recommend(
        self,
        context: CausalFrame | pd.DataFrame,
        window: tuple[int, int],
        target: float = DEFAULT_TARGET,
        levers: Sequence[Lever] = DEFAULT_LEVERS,
    ) -> Recommendation:
        """Set the top-SHAP actionable feature to its healthy (median non-outage) level."""
        df = context.data if isinstance(context, CausalFrame) else context
        seg = df.iloc[window[0] : window[1]]
        ranking = self.shap_ranking(seg)
        by_name = {lv.variable: lv for lv in levers}
        current = current_levels(df, window, levers)
        risk_before = float(self.predict_proba(seg).mean())

        chosen = next(((f, s) for f, s in ranking if f in by_name), None)
        if chosen is None:
            return Recommendation("naive", window, target, risk_before, None, False)
        lever = by_name[chosen[0]]
        value = lever.clip(self.healthy[lever.variable])
        # Predicted risk as the predictive model sees it: the same minutes with the feature
        # moved to its healthy level (no causal propagation -- this is the trap).
        moved = seg.copy()
        moved[lever.variable] = value
        risk_after = float(self.predict_proba(moved).mean())
        best = make_candidate([(lever, value)], current, risk_after)
        alternatives = []
        for f, _ in ranking:
            if f in by_name and f != lever.variable:
                lv = by_name[f]
                alternatives.append(
                    make_candidate([(lv, lv.clip(self.healthy[f]))], current, np.nan)
                )
        return Recommendation(
            method="naive",
            window=(int(window[0]), int(window[1])),
            target=target,
            risk_before=risk_before,
            best=best,
            meets_target=risk_after <= target,
            alternatives=tuple(alternatives),
            details={
                "shap_ranking": [{"feature": f, "mean_abs_shap": round(s, 6)} for f, s in ranking],
                "top_feature": ranking[0][0],
                "chosen_lever": lever.variable,
                "skipped_non_actionable": [
                    f for f, _ in ranking[: [f for f, _ in ranking].index(lever.variable)]
                ],
            },
        )
