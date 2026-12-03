"""The learned side of live sessions: discovered graph + fitted model, cached for reuse.

Learning a full session takes tens of seconds, so results are cached at three levels:

1. **Memory:** one ``Learned`` per ``(seed, fast)`` for the life of the process.
2. **Disk:** a pickle under ``CACHE_DIR`` (default ``<repo>/.cache``), keyed by seed, size and
   a fingerprint of the learning code, so a code change never serves a stale model. Files
   are written atomically by this process; a file that fails to load is discarded and the
   model is relearned. Only point ``CACHE_DIR`` at a directory this service owns.
3. **Warm-up:** ``WARMUP=full|fast|both`` learns in a background thread at startup, so the
   first session does not wait (Docker sets ``full``).

Each ``(seed, fast)`` has its own lock, so a fast session never waits behind a full one.
"""

from __future__ import annotations

import hashlib
import logging
import os
import pickle
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from causaltwin import __version__
from causaltwin.config import get_settings
from causaltwin.discovery import DiscoveredGraph, benchmark_frame, discover
from causaltwin.ingest import CausalFrame
from causaltwin.model import StructuralModel

log = logging.getLogger(__name__)

CACHE_FORMAT = 1
PACKAGE_DIR = Path(__file__).resolve().parents[1]
REPO_CACHE = Path(__file__).resolve().parents[3] / ".cache"
# Code whose output the cache stores: any change to these invalidates every cached model.
FINGERPRINT_PACKAGES = ("simulator", "ingest", "discovery", "model", "confidence")

State = Literal["idle", "learning", "ready", "failed"]


@dataclass
class Learned:
    graph: DiscoveredGraph
    model: StructuralModel
    train_frame: CausalFrame
    discovery_frame: CausalFrame


@dataclass
class Status:
    state: State = "idle"
    source: str | None = None  # memory | disk | learned
    seconds: float | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "state": self.state,
            "source": self.source,
            "seconds": None if self.seconds is None else round(self.seconds, 2),
            "error": self.error,
        }


_memory: dict[tuple[int, bool], Learned] = {}
_ensembles: dict[tuple[int, bool, int], object] = {}
_status: dict[tuple[int, bool], Status] = {}
_locks: dict[tuple, threading.Lock] = {}
_guard = threading.Lock()
_fingerprint: str | None = None


def code_fingerprint() -> str:
    """Hash of the package version and the source of the learning code."""
    global _fingerprint
    if _fingerprint is None:
        h = hashlib.sha1(f"{__version__}/{CACHE_FORMAT}".encode())
        for pkg in FINGERPRINT_PACKAGES:
            for path in sorted((PACKAGE_DIR / pkg).glob("*.py")):
                h.update(path.name.encode())
                h.update(path.read_bytes())
        _fingerprint = h.hexdigest()[:12]
    return _fingerprint


def cache_dir() -> Path | None:
    cfg = get_settings()
    if not cfg.cache_enabled:
        return None
    return Path(cfg.cache_dir) if cfg.cache_dir else REPO_CACHE


def cache_path(seed: int, fast: bool) -> Path | None:
    base = cache_dir()
    if base is None:
        return None
    size = "fast" if fast else "full"
    return base / f"learned-seed{seed}-{size}-{code_fingerprint()}.pkl"


def _load(path: Path | None) -> Learned | None:
    if path is None or not path.is_file():
        return None
    try:
        with path.open("rb") as f:
            obj = pickle.load(f)  # noqa: S301 - written by this service (see module docstring)
        if not isinstance(obj, Learned):
            raise TypeError(f"unexpected cache object {type(obj).__name__}")
        return obj
    except Exception as exc:  # noqa: BLE001 - a bad cache file is discarded, never fatal
        log.warning("Discarding unreadable model cache %s: %s", path, exc)
        path.unlink(missing_ok=True)
        return None


def _save(path: Path | None, learned: object) -> None:
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(fd, "wb") as f:
            pickle.dump(learned, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)
    except OSError as exc:
        log.warning("Could not write model cache %s: %s", path, exc)


def build(seed: int, fast: bool) -> Learned:
    """Learn the graph and model from scratch.

    ``fast`` uses a smaller setup (2-day discovery, 3-day history) for tests and quick
    demos; the default matches the evaluated pipeline (3-day discovery benchmark, 7-day
    history). Both use ``gbm_linear``.
    """
    if fast:
        data = benchmark_frame(seed, n_steps=2880, n_events=8)
        train = benchmark_frame(seed, n_steps=4320, n_events=12)
    else:
        data = benchmark_frame(seed)
        train = benchmark_frame(seed, n_steps=10080, n_events=40)
    graph = discover(data)
    model = StructuralModel.fit(train, graph, "gbm_linear", seed=seed)
    return Learned(graph, model, train, data)


def _lock(key: tuple) -> threading.Lock:
    with _guard:
        return _locks.setdefault(key, threading.Lock())


def learned_for(seed: int, fast: bool) -> Learned:
    """Cached ``Learned`` for ``(seed, fast)``: memory, then disk, then learn and save."""
    key = (seed, fast)
    if key in _memory:
        return _memory[key]
    with _lock(key):
        if key in _memory:
            return _memory[key]
        status = _status.setdefault(key, Status())
        status.state, status.error = "learning", None
        t0 = time.perf_counter()
        try:
            path = cache_path(seed, fast)
            learned = _load(path)
            source = "disk"
            if learned is None:
                learned = build(seed, fast)
                _save(path, learned)
                source = "learned"
        except Exception as exc:
            status.state, status.error = "failed", f"{type(exc).__name__}: {exc}"
            raise
        _memory[key] = learned
        status.state, status.source = "ready", source
        status.seconds = time.perf_counter() - t0
        log.info("Learned side %s ready from %s in %.1fs", key, source, status.seconds)
        return learned


def status(seed: int | None = None) -> dict[str, object]:
    """Warm-up state of the full and fast learned side for ``seed`` (default seed)."""
    seed = get_settings().random_seed if seed is None else seed
    out: dict[str, object] = {}
    for fast in (False, True):
        key = (seed, fast)
        st = _status.get(key)
        if key in _memory and (st is None or st.state != "ready"):
            st = Status("ready", "memory")
        out["fast" if fast else "full"] = (st or Status()).to_dict()
    return out


def fit_ensemble(learned: Learned, k: int, seed: int) -> object:
    """``k`` models on subsamples of the training data, for effect intervals (section 5.2)."""
    from causaltwin.confidence import ModelEnsemble

    return ModelEnsemble.fit(
        learned.train_frame, learned.graph, k=k, regressor=learned.model.regressor, seed=seed
    )


def ensemble_cache_path(seed: int, fast: bool, k: int) -> Path | None:
    path = cache_path(seed, fast)
    return None if path is None else path.with_name(path.stem + f"-ens{k}" + path.suffix)


def ensemble_for(seed: int, fast: bool, k: int) -> object:
    """Cached interval ensemble for the learned side of ``(seed, fast)``: memory, disk, fit.

    Fitting ``k`` models is the slowest part of a what-if with intervals (minutes on a small
    CPU), so it is cached like the model and can be built into an image.
    """
    key = (seed, fast, k)
    if key in _ensembles:
        return _ensembles[key]
    with _lock(key):
        if key in _ensembles:
            return _ensembles[key]
        path = ensemble_cache_path(seed, fast, k)
        ensemble = None
        if path is not None and path.is_file():
            try:
                with path.open("rb") as f:
                    ensemble = pickle.load(f)  # noqa: S301 - written by this service
            except Exception as exc:  # noqa: BLE001 - a bad cache file is discarded
                log.warning("Discarding unreadable ensemble cache %s: %s", path, exc)
                path.unlink(missing_ok=True)
        if ensemble is None:
            ensemble = fit_ensemble(learned_for(seed, fast), k, seed)
            _save(path, ensemble)
        _ensembles[key] = ensemble
        return ensemble


def prebuild(spec: str, seed: int | None = None, ensemble_k: int = 3) -> dict[str, object]:
    """Learn and cache the model and its interval ensemble now (used at image build time)."""
    seed = get_settings().random_seed if seed is None else seed
    sizes = {"full": (False,), "fast": (True,), "both": (False, True)}.get(spec, ())
    for fast in sizes:
        learned_for(seed, fast)
        ensemble_for(seed, fast, ensemble_k)
    return status(seed)


def warm_up(spec: str, seed: int | None = None) -> threading.Thread | None:
    """Learn ``full``, ``fast`` or ``both`` in a background thread; ``none`` does nothing."""
    sizes = {"full": (False,), "fast": (True,), "both": (False, True)}.get(spec, ())
    if not sizes:
        return None
    seed = get_settings().random_seed if seed is None else seed

    def run() -> None:
        for fast in sizes:
            try:
                learned_for(seed, fast)
            except Exception:  # noqa: BLE001 - reported through status(), not raised
                log.exception("Warm-up of %s failed", (seed, fast))

    thread = threading.Thread(target=run, name="causaltwin-warmup", daemon=True)
    thread.start()
    return thread


def clear_memory() -> None:
    """Forget in-memory results (tests)."""
    with _guard:
        _memory.clear()
        _status.clear()
        _ensembles.clear()


if __name__ == "__main__":  # python -m causaltwin.api.learned full|fast|both
    import sys

    # Go through the imported module: objects pickled from ``__main__`` would name their class
    # ``__main__.Learned``, which the server cannot load, so the prebuilt cache would be discarded.
    from causaltwin.api import learned as _module

    print(_module.prebuild(sys.argv[1] if len(sys.argv) > 1 else "full"))
