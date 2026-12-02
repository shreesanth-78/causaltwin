"""Mechanism-residual drift detection and re-learning (methodology 5.4)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

from causaltwin.discovery.evaluate import evaluate_graph
from causaltwin.discovery.graph import DiscoveredGraph
from causaltwin.discovery.windowed import DiscoveryConfig, discover
from causaltwin.ingest import CausalFrame
from causaltwin.model import StructuralModel


def one_step_residuals(model: StructuralModel, data: pd.DataFrame) -> dict[str, np.ndarray]:
    """Observed minus predicted value of every metric node, from observed parents.

    Element ``i`` of each array is the residual at row ``i + model.max_lag``.
    """
    n = len(data)
    lag = model.max_lag
    out: dict[str, np.ndarray] = {}
    for name, node in model.nodes.items():
        if node.is_outcome:
            continue
        x = np.column_stack([data[p].to_numpy(float)[lag - lg : n - lg] for p, lg in node.parents])
        y = data[name].to_numpy(float)[lag:]
        out[name] = y - np.clip(node.predict(x), node.lower, node.upper)
    return out


@dataclass(frozen=True)
class WindowCheck:
    start: int
    end: int
    flagged: tuple[str, ...]
    statistics: dict[str, tuple[float, float]]  # node -> (KS p-value, |mean shift| in sd)

    def to_dict(self) -> dict[str, object]:
        return {
            "start": self.start,
            "end": self.end,
            "flagged": list(self.flagged),
            "statistics": {
                k: {"ks_p": round(p, 6), "mean_shift_sd": round(s, 4)}
                for k, (p, s) in self.statistics.items()
            },
        }


@dataclass(frozen=True)
class DriftScan:
    reference: tuple[int, int]
    windows: tuple[WindowCheck, ...]
    drift: bool
    change_point: int | None
    detected_at: int | None  # end of the window that confirmed the drift
    changed_nodes: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "reference": list(self.reference),
            "drift": self.drift,
            "change_point": self.change_point,
            "detected_at": self.detected_at,
            "changed_nodes": list(self.changed_nodes),
            "n_windows": len(self.windows),
            "flagged_windows": [w.to_dict() for w in self.windows if w.flagged],
        }


def _robust_scale(x: np.ndarray) -> float:
    mad = float(np.median(np.abs(x - np.median(x))))
    return 1.4826 * mad if mad > 0 else (float(x.std()) or 1e-12)


def refine_change_point(r: np.ndarray, lo: int, hi: int, offset: int) -> int:
    """Best single mean-change split of residuals ``r`` over stream rows ``[lo, hi)``."""
    seg = r[lo - offset : hi - offset]
    n = len(seg)
    if n < 4:
        return lo
    csum = np.cumsum(seg)
    k = np.arange(1, n)
    left = csum[:-1] / k
    right = (csum[-1] - csum[:-1]) / (n - k)
    score = np.abs(left - right) * np.sqrt(k * (n - k) / n)
    return lo + int(np.argmax(score)) + 1


@dataclass(frozen=True)
class DriftDetector:
    """Flags a node when its one-step residuals in a window differ from the reference:
    KS p-value < ``alpha / n_nodes`` **and** a robust shift (median difference in MAD-scaled
    units) >= ``min_shift``. Incidents move only a minority of a window's minutes, so they
    barely move the median; a changed mechanism moves all of them. Drift = some node flagged
    in ``consecutive`` consecutive windows; the change point is then refined by the best
    mean-change split of that node's residuals."""

    window: int = 720
    step: int = 360
    alpha: float = 0.01
    min_shift: float = 1.0
    consecutive: int = 2
    reference_len: int = 1440

    def scan(self, model: StructuralModel, stream: CausalFrame | pd.DataFrame) -> DriftScan:
        data = stream.data if isinstance(stream, CausalFrame) else stream
        if len(data) < self.reference_len + self.window:
            raise ValueError("Stream too short for the reference period and one window")
        resid = one_step_residuals(model, data)
        offset = model.max_lag
        ref_end = self.reference_len - offset
        reference = {k: r[:ref_end] for k, r in resid.items()}
        threshold = self.alpha / max(1, len(resid))

        checks: list[WindowCheck] = []
        streak: dict[str, int] = {}
        change_point = detected_at = None
        changed: set[str] = set()
        for a in range(self.reference_len, len(data) - self.window + 1, self.step):
            b = a + self.window
            stats_w: dict[str, tuple[float, float]] = {}
            flagged = []
            for name, r in resid.items():
                w = r[a - offset : b - offset]
                ref = reference[name]
                shift = abs(float(np.median(w) - np.median(ref))) / _robust_scale(ref)
                p = float(stats.ks_2samp(w, ref).pvalue)
                stats_w[name] = (p, shift)
                if p < threshold and shift >= self.min_shift:
                    flagged.append(name)
            checks.append(WindowCheck(a, b, tuple(sorted(flagged)), stats_w))
            for name in resid:
                streak[name] = streak.get(name, 0) + 1 if name in flagged else 0
            confirmed = [n for n, s in streak.items() if s >= self.consecutive]
            if confirmed and change_point is None:
                first = a - (self.consecutive - 1) * self.step
                strongest = max(confirmed, key=lambda n: stats_w[n][1])
                # The split needs pre-change data in its segment: reach back a full window,
                # into the (known stable) reference period if the change sits at its edge.
                lo = max(offset, first - self.window)
                change_point = refine_change_point(resid[strongest], lo, b, offset)
                detected_at = b
                changed = set(confirmed)
                break
        return DriftScan(
            reference=(0, self.reference_len),
            windows=tuple(checks),
            drift=change_point is not None,
            change_point=change_point,
            detected_at=detected_at,
            changed_nodes=tuple(sorted(changed)),
        )


@dataclass
class DriftReport:
    status: str  # stable | drift_detected | relearned
    scan: DriftScan
    true_change_point: int | None = None
    old_graph: DiscoveredGraph | None = None
    new_graph: DiscoveredGraph | None = None
    new_model: StructuralModel | None = None
    edges_added: tuple[tuple[str, str], ...] = ()
    edges_removed: tuple[tuple[str, str], ...] = ()
    scores: dict[str, float] = field(default_factory=dict)

    @property
    def detection_delay(self) -> int | None:
        if self.scan.detected_at is None or self.true_change_point is None:
            return None
        return self.scan.detected_at - self.true_change_point

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "scan": self.scan.to_dict(),
            "true_change_point": self.true_change_point,
            "detection_delay": self.detection_delay,
            "edges_added": [list(e) for e in self.edges_added],
            "edges_removed": [list(e) for e in self.edges_removed],
            "scores": {k: round(v, 4) for k, v in self.scores.items()},
            "new_graph": self.new_graph.to_dict() if self.new_graph else None,
        }


def monitor(
    model: StructuralModel,
    graph: DiscoveredGraph,
    stream: CausalFrame,
    detector: DriftDetector | None = None,
    config: DiscoveryConfig | None = None,
    min_relearn: int = 1440,
    regressor: str = "gbm_linear",
    truth_before: Iterable[tuple[str, str, int]] | None = None,
    truth_after: Iterable[tuple[str, str, int]] | None = None,
    true_change_point: int | None = None,
) -> DriftReport:
    """Scan ``stream`` for drift; on drift, re-learn graph and model from the change point.

    ``truth_*`` (optional, evaluation only) add graph F1 scores to the report.
    """
    detector = detector or DriftDetector()
    scan = detector.scan(model, stream)
    scores: dict[str, float] = {}
    if truth_before is not None:
        scores["old_graph_f1_before"] = evaluate_graph(graph, list(truth_before)).f1
    if truth_after is not None:
        scores["old_graph_f1_after"] = evaluate_graph(graph, list(truth_after)).f1
    if not scan.drift:
        return DriftReport("stable", scan, true_change_point, graph, scores=scores)
    post = len(stream) - scan.change_point
    if post < min_relearn:
        return DriftReport("drift_detected", scan, true_change_point, graph, scores=scores)

    recent = stream.slice(scan.change_point, len(stream))
    new_graph = discover(recent, config)
    new_model = StructuralModel.fit(recent, new_graph, regressor, seed=model.seed)
    old, new = graph.directed_summary(), new_graph.directed_summary()
    if truth_after is not None:
        scores["new_graph_f1_after"] = evaluate_graph(new_graph, list(truth_after)).f1
    return DriftReport(
        "relearned",
        scan,
        true_change_point,
        graph,
        new_graph,
        new_model,
        edges_added=tuple(sorted(new - old)),
        edges_removed=tuple(sorted(old - new)),
        scores=scores,
    )
