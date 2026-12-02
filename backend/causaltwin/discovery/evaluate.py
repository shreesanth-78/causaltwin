"""Compare a discovered graph with the ground truth (methodology section 2.5)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass

from causaltwin.discovery.graph import DiscoveredGraph


@dataclass(frozen=True)
class PRF:
    precision: float
    recall: float
    f1: float
    tp: int
    fp: int
    fn: int


def prf(predicted: set, truth: set) -> PRF:
    tp = len(predicted & truth)
    fp = len(predicted - truth)
    fn = len(truth - predicted)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return PRF(round(precision, 4), round(recall, 4), round(f1, 4), tp, fp, fn)


@dataclass(frozen=True)
class ConfounderReport:
    confounder: str
    true_children: tuple[str, ...]
    recovered_children: tuple[str, ...]
    child_recall: float
    spurious_sibling_edges: tuple[tuple[str, str], ...]
    reversed_into_confounder: tuple[str, ...]

    @property
    def recovered(self) -> bool:
        return (
            self.child_recall == 1.0
            and not self.spurious_sibling_edges
            and not self.reversed_into_confounder
        )


@dataclass(frozen=True)
class GraphEvaluation:
    method: str
    skeleton: PRF
    directed: PRF
    lagged: PRF
    orientation_accuracy: float
    shd: int
    missing: tuple[tuple[str, str], ...]
    extra: tuple[tuple[str, str], ...]
    misoriented: tuple[tuple[str, str], ...]
    confounders: tuple[ConfounderReport, ...]

    @property
    def f1(self) -> float:
        """Headline graph F1 = directed summary-graph F1."""
        return self.directed.f1

    def to_dict(self) -> dict[str, object]:
        d = asdict(self)
        d["f1"] = self.f1
        for c, rep in zip(d["confounders"], self.confounders, strict=True):
            c["recovered"] = rep.recovered
        return d


def evaluate_graph(
    graph: DiscoveredGraph,
    truth_edges: Iterable[tuple[str, str, int]] | None = None,
    confounders: Iterable[str] | None = None,
) -> GraphEvaluation:
    """Score ``graph`` against ``truth_edges`` (default: the simulator ground truth)."""
    if truth_edges is None or confounders is None:
        from causaltwin.simulator import CONFOUNDERS, EDGES

        truth_edges = EDGES if truth_edges is None else truth_edges
        confounders = CONFOUNDERS if confounders is None else confounders
    truth = [(p, c, lag) for p, c, lag in truth_edges if p != c]
    truth_dir = {(p, c) for p, c, _ in truth}
    truth_skel = {frozenset(e) for e in truth_dir}

    pred_dir = graph.directed_summary()
    pred_skel = graph.skeleton()

    found = pred_skel & truth_skel
    correct = {frozenset(e) for e in pred_dir & truth_dir}
    orientation = len(correct) / len(found) if found else 0.0

    missing = sorted(e for e in truth_dir if frozenset(e) not in pred_skel)
    # Extra: adjacencies absent from the truth, plus reversed duplicates of a correctly
    # predicted edge (truth X -> Y, predicted both X -> Y and Y -> X).
    extra = sorted(
        [tuple(sorted(pair)) for pair in pred_skel if pair not in truth_skel]
        + [(s, t) for s, t in pred_dir if (t, s) in truth_dir and (t, s) in pred_dir]
    )
    misoriented = sorted(
        e for e in truth_dir if frozenset(e) in pred_skel and frozenset(e) not in correct
    )
    shd = len(missing) + len(extra) + len(misoriented)

    reports = tuple(_confounder_report(c, truth_dir, pred_dir, pred_skel) for c in confounders)
    return GraphEvaluation(
        method=graph.method,
        skeleton=prf(pred_skel, truth_skel),
        directed=prf(pred_dir, truth_dir),
        lagged=prf(graph.lagged_triples(), set(truth)),
        orientation_accuracy=round(orientation, 4),
        shd=shd,
        missing=tuple(missing),
        extra=tuple(extra),  # type: ignore[arg-type]
        misoriented=tuple(misoriented),
        confounders=reports,
    )


def _confounder_report(
    conf: str,
    truth_dir: set[tuple[str, str]],
    pred_dir: set[tuple[str, str]],
    pred_skel: set[frozenset[str]],
) -> ConfounderReport:
    children = sorted(c for p, c in truth_dir if p == conf)
    recovered = sorted(c for c in children if (conf, c) in pred_dir)
    truth_pairs = {frozenset(e) for e in truth_dir}
    spurious = sorted(
        tuple(sorted(pair))
        for pair in pred_skel
        if pair <= set(children) and len(pair) == 2 and pair not in truth_pairs
    )
    reversed_in = sorted(s for s, t in pred_dir if t == conf and (s, conf) not in truth_dir)
    return ConfounderReport(
        confounder=conf,
        true_children=tuple(children),
        recovered_children=tuple(recovered),
        child_recall=round(len(recovered) / len(children), 4) if children else 0.0,
        spurious_sibling_edges=tuple(spurious),  # type: ignore[arg-type]
        reversed_into_confounder=tuple(reversed_in),
    )
