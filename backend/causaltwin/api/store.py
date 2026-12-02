"""In-memory store for discoveries and fitted models (bounded, insertion-ordered)."""

from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Generic, TypeVar

from causaltwin.discovery import DiscoveredGraph, GraphEvaluation
from causaltwin.ingest import CausalFrame
from causaltwin.model import StructuralModel

T = TypeVar("T")


@dataclass
class DiscoveryRecord:
    id: str
    seed: int
    n_steps: int
    n_events: int
    frame: CausalFrame | None
    graph: DiscoveredGraph
    evaluation: GraphEvaluation
    stability: dict = field(default_factory=dict)  # (n_boot, fraction) -> StabilityReport


@dataclass
class ModelRecord:
    id: str
    discovery_id: str
    model: StructuralModel
    train_frame: CausalFrame | None = None
    baseline: object | None = None  # NaiveBaseline, fitted lazily on train_frame
    ensembles: dict = field(default_factory=dict)  # k -> ModelEnsemble, fitted lazily


class BoundedStore(Generic[T]):
    def __init__(self, max_items: int = 32) -> None:
        self._items: OrderedDict[str, T] = OrderedDict()
        self._max = max_items
        self._lock = threading.Lock()

    def put(self, key: str, item: T) -> None:
        with self._lock:
            self._items[key] = item
            self._items.move_to_end(key)
            while len(self._items) > self._max:
                self._items.popitem(last=False)

    def get(self, key: str) -> T | None:
        with self._lock:
            return self._items.get(key)

    def __contains__(self, key: str) -> bool:
        return self.get(key) is not None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


def make_id(prefix: str, payload: dict) -> str:
    """Deterministic id from the request payload: the same request maps to the same id."""
    digest = hashlib.sha1(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    return f"{prefix}_{digest[:10]}"


discoveries: BoundedStore[DiscoveryRecord] = BoundedStore()
models: BoundedStore[ModelRecord] = BoundedStore()
