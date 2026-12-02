"""Time-aligned frame of metrics, events and outcome used by causal discovery.

See ``docs/methodology.md`` section 2.1.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from typing import Literal

import numpy as np
import pandas as pd

EVENT_LOG_COLUMNS = ["kind", "start", "end", "magnitude", "label"]
DEFAULT_EVENT_KINDS: tuple[str, ...] = ("traffic_spike", "deploy", "config_push")
DEFAULT_OUTCOME = "outage"

Role = Literal["metric", "event", "outcome"]


@dataclass(frozen=True)
class CausalFrame:
    """Wide, regularly sampled table with a role for every column."""

    data: pd.DataFrame
    metrics: tuple[str, ...]
    events: tuple[str, ...]
    outcome: str | None = None
    event_log: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=EVENT_LOG_COLUMNS))
    freq: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        expected = list(self.columns)
        missing = [c for c in expected if c not in self.data.columns]
        if missing:
            raise ValueError(f"Frame is missing columns: {missing}")
        if len(set(expected)) != len(expected):
            raise ValueError("A column cannot have two roles")
        if self.data[expected].isna().any().any():
            raise ValueError("CausalFrame data must not contain NaN")
        if not self.data.index.is_monotonic_increasing or self.data.index.has_duplicates:
            raise ValueError("Index must be strictly increasing")

    @property
    def columns(self) -> tuple[str, ...]:
        return self.metrics + self.events + ((self.outcome,) if self.outcome else ())

    @property
    def roles(self) -> dict[str, Role]:
        roles: dict[str, Role] = {m: "metric" for m in self.metrics}
        roles.update({e: "event" for e in self.events})
        if self.outcome:
            roles[self.outcome] = "outcome"
        return roles

    def __len__(self) -> int:
        return len(self.data)

    def slice(self, start: int, stop: int) -> CausalFrame:
        """Positional slice ``[start, stop)``; the event log keeps overlapping events."""
        data = self.data.iloc[start:stop]
        log = self.event_log
        if len(log) and len(data) and pd.api.types.is_numeric_dtype(log["start"]):
            lo, hi = data.index[0], data.index[-1]
            log = log[(log["end"] > lo) & (log["start"] <= hi)]
        return replace(self, data=data, event_log=log.reset_index(drop=True))

    def windows(self, size: int, step: int) -> Iterator[tuple[int, CausalFrame]]:
        """Sliding windows ``(start, frame)``; the last window is aligned to the end."""
        if size <= 0 or step <= 0:
            raise ValueError("size and step must be positive")
        n = len(self)
        if n <= size:
            yield 0, self
            return
        starts = list(range(0, n - size + 1, step))
        if starts[-1] != n - size:
            starts.append(n - size)
        for s in starts:
            yield s, self.slice(s, s + size)

    def for_discovery(
        self, min_std: float = 1e-9, log_skewed: bool = False, skew_threshold: float = 2.0
    ) -> tuple[pd.DataFrame, list[str]]:
        """Discovery matrix and the list of dropped (constant) columns.

        Metrics are z-scored; events and outcome stay on their native scale. With
        ``log_skewed``, non-negative metrics whose skewness exceeds ``skew_threshold``
        (typically latencies) are ``log1p``-transformed first.
        """
        df = self.data[list(self.columns)].astype(float)
        if log_skewed:
            for m in self.metrics:
                col = df[m]
                if (col >= 0).all() and col.skew() > skew_threshold:
                    df[m] = np.log1p(col)
        std = df.std(ddof=0)
        dropped = [c for c in df.columns if not std[c] > min_std]
        df = df.drop(columns=dropped)
        for m in self.metrics:
            if m in df.columns:
                df[m] = (df[m] - df[m].mean()) / std[m]
        return df, dropped


# --- adapters ------------------------------------------------------------------------------


def from_simulation(result, run: int = 0, include_outcome: bool = True) -> CausalFrame:
    """Build a frame from a :class:`causaltwin.simulator.SimulationResult` run."""
    from causaltwin.simulator import EVENT_VARIABLES, OUTCOME, VARIABLE_NAMES

    df = result.to_frame(run).astype(float)
    events = tuple(EVENT_VARIABLES)
    metrics = tuple(v for v in VARIABLE_NAMES if v not in events and v != OUTCOME)
    return CausalFrame(
        data=df,
        metrics=metrics,
        events=events,
        outcome=OUTCOME if include_outcome else None,
        event_log=result.event_log(),
        freq="1min",
        metadata={"source": "simulator", "scenario": result.scenario.name, "seed": result.seed},
    )


def _wide_metrics(metrics: pd.DataFrame, time_col: str) -> pd.DataFrame:
    if {"metric", "value"} <= set(metrics.columns):
        wide = metrics.pivot_table(index=time_col, columns="metric", values="value", aggfunc="mean")
        wide.columns.name = None
        return wide
    return metrics.set_index(time_col)


def from_tables(
    metrics: pd.DataFrame,
    events: pd.DataFrame | None = None,
    *,
    time_col: str = "timestamp",
    freq: str | None = "1min",
    outcome: str | None = None,
    event_kinds: tuple[str, ...] = DEFAULT_EVENT_KINDS,
    max_gap: int = 5,
) -> CausalFrame:
    """Normalise tabular metrics (wide or long) and an event log into a frame.

    ``time_col`` holds timestamps (resampled to ``freq``) or integer steps (``freq=None``).
    """
    wide = _wide_metrics(metrics, time_col).sort_index()
    use_time = pd.api.types.is_datetime64_any_dtype(wide.index) or (
        freq is not None and not pd.api.types.is_integer_dtype(wide.index)
    )
    if use_time:
        wide.index = pd.to_datetime(wide.index)
        agg = {c: ("max" if c == outcome else "mean") for c in wide.columns}
        wide = wide.resample(freq).agg(agg)
    else:
        wide.index = wide.index.astype(int)
        wide = wide.groupby(level=0).mean()
        wide = wide.reindex(range(int(wide.index.min()), int(wide.index.max()) + 1))
        freq = None
    wide = wide.interpolate(limit=max_gap, limit_area="inside").dropna()
    if wide.empty:
        raise ValueError("No complete rows after alignment")

    log = _normalise_event_log(events, use_time)
    for kind in event_kinds:
        wide[kind] = 0.0
    for ev in log.itertuples(index=False):
        if ev.kind not in event_kinds:
            continue
        if use_time:
            step = pd.Timedelta(pd.tseries.frequencies.to_offset(freq))
            mask = (wide.index + step > ev.start) & (wide.index < ev.end)
        else:
            mask = (wide.index >= ev.start) & (wide.index < ev.end)
        wide.loc[mask, ev.kind] = np.maximum(wide.loc[mask, ev.kind], ev.magnitude)

    metric_cols = tuple(c for c in wide.columns if c not in event_kinds and c != outcome)
    if outcome is not None:
        wide[outcome] = (wide[outcome] > 0).astype(float)
    wide.index.name = "timestamp" if use_time else "minute"
    return CausalFrame(
        data=wide,
        metrics=metric_cols,
        events=tuple(event_kinds),
        outcome=outcome,
        event_log=log,
        freq=freq,
        metadata={"source": "tables"},
    )


def _normalise_event_log(events: pd.DataFrame | None, use_time: bool) -> pd.DataFrame:
    if events is None or len(events) == 0:
        return pd.DataFrame(columns=EVENT_LOG_COLUMNS)
    missing = {"kind", "start", "end"} - set(events.columns)
    if missing:
        raise ValueError(f"Event log is missing columns: {sorted(missing)}")
    log = events.copy()
    if "magnitude" not in log:
        log["magnitude"] = 1.0
    if "label" not in log:
        log["label"] = ""
    if use_time:
        log["start"] = pd.to_datetime(log["start"])
        log["end"] = pd.to_datetime(log["end"])
    log["magnitude"] = log["magnitude"].astype(float).clip(0.0, 1.0)
    return log[EVENT_LOG_COLUMNS].sort_values("start").reset_index(drop=True)


def read_csv(
    metrics_path: str,
    events_path: str | None = None,
    **kwargs,
) -> CausalFrame:
    """CSV wrapper around :func:`from_tables`."""
    time_col = kwargs.get("time_col", "timestamp")
    metrics = pd.read_csv(metrics_path)
    if kwargs.get("freq", "1min") is not None and time_col in metrics:
        metrics[time_col] = pd.to_datetime(metrics[time_col])
    events = pd.read_csv(events_path) if events_path else None
    return from_tables(metrics, events, **kwargs)


def to_tables(frame: CausalFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Inverse of :func:`from_tables` (wide metrics + event log), e.g. for CSV export."""
    cols = list(frame.metrics) + ([frame.outcome] if frame.outcome else [])
    metrics = frame.data[cols].reset_index().rename(columns={frame.data.index.name: "timestamp"})
    return metrics, frame.event_log.copy()
