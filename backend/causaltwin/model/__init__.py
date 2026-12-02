"""Learned structural causal model: per-node equations, ``do()`` rollouts, truth comparison.

See ``docs/methodology.md`` section 3.
"""

from causaltwin.model.evaluation import (
    DEFAULT_CASES,
    CaseResult,
    ComparisonSummary,
    compare_case,
    compare_to_truth,
)
from causaltwin.model.regressors import REGRESSORS, make_classifier, make_regressor
from causaltwin.model.structural import (
    Intervention,
    NodeModel,
    RolloutResult,
    StructuralModel,
    as_interventions,
)

__all__ = [
    "DEFAULT_CASES",
    "REGRESSORS",
    "CaseResult",
    "ComparisonSummary",
    "Intervention",
    "NodeModel",
    "RolloutResult",
    "StructuralModel",
    "as_interventions",
    "compare_case",
    "compare_to_truth",
    "make_classifier",
    "make_regressor",
]
