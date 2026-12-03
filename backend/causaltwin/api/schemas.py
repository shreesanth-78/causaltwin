"""Request / response models for the HTTP API (methodology section 3.5)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

SEED_MAX = 2**32 - 1  # numpy seeds must fit in an unsigned 32-bit integer


class EventOut(BaseModel):
    kind: str
    start: int
    end: int
    magnitude: float
    label: str


class ScenarioOut(BaseModel):
    name: str
    description: str
    n_steps: int
    incident_window: tuple[int, int] | None
    events: list[EventOut]


class EdgeOut(BaseModel):
    source: str
    target: str
    lag: int


class TruthGraphOut(BaseModel):
    variables: list[dict[str, Any]]
    edges: list[EdgeOut]
    self_lags: list[str]
    confounders: list[str]
    outcome: str


class DiscoveryRequest(BaseModel):
    seed: int | None = Field(None, ge=0, le=SEED_MAX)
    n_steps: int = Field(4320, ge=200, le=20160)
    n_events: int = Field(12, ge=1, le=100)
    method: Literal["pcmciplus", "pc", "granger"] = "pcmciplus"
    tau_max: int = Field(1, ge=1, le=5)
    alpha: float = Field(0.05, gt=0, lt=0.5)
    window: int | None = Field(1440, ge=100)
    step: int = Field(720, ge=1)
    min_support: float = Field(0.5, gt=0, le=1)
    log_skewed: bool = True
    event_regimes: bool = False


class LinkOut(BaseModel):
    source: str
    target: str
    lag: int
    kind: str
    strength: float
    pvalue: float
    support: float


class GraphOut(BaseModel):
    method: str
    variables: list[str]
    dropped: list[str]
    n_windows: int
    settings: dict[str, Any]
    links: list[LinkOut]


class DiscoveryOut(BaseModel):
    id: str
    seed: int
    n_steps: int
    graph: GraphOut
    evaluation: dict[str, Any]


class StabilityOut(BaseModel):
    id: str
    links: list[LinkOut]


class FuseRequest(BaseModel):
    ids: list[str] = Field(..., min_length=1)
    min_support: float = Field(0.5, gt=0, le=1)


class FuseOut(BaseModel):
    id: str
    sources: list[str]
    graph: GraphOut
    evaluation: dict[str, Any]
    stability: list[LinkOut]


class ModelRequest(BaseModel):
    discovery_id: str
    regressor: Literal["gbm", "gbm_linear", "linear"] = "gbm_linear"
    train_steps: int | None = Field(
        10080,
        ge=200,
        le=40320,
        description="Simulated training history (steps); null = reuse the discovery data",
    )
    train_events: int | None = Field(40, ge=1, le=200)


class ModelOut(BaseModel):
    id: str
    discovery_id: str
    summary: dict[str, Any]


class InterventionIn(BaseModel):
    variable: str
    value: float
    start: int | None = None
    end: int | None = None

    @model_validator(mode="after")
    def _window(self) -> InterventionIn:
        if self.start is not None and self.end is not None and self.start >= self.end:
            raise ValueError("start must be < end")
        return self


class WhatIfRequest(BaseModel):
    model_id: str
    scenario: str
    interventions: list[InterventionIn] = Field(..., min_length=1)
    n_runs: int = Field(30, ge=1, le=500)
    seed: int | None = Field(None, ge=0, le=SEED_MAX)
    window: tuple[int, int] | None = None
    warmup: int = Field(60, ge=0, le=1440)
    compare_truth: bool = False
    trajectories: list[str] = Field(default_factory=lambda: ["api_latency_ms", "error_rate"])
    uncertainty: bool = Field(False, description="Add an ensemble interval for the effect")
    ensemble_size: int = Field(5, ge=2, le=20)
    level: float = Field(0.95, description="Interval level: 0.8, 0.9, 0.95 or 0.99")


class ProbabilityOut(BaseModel):
    observed: float
    intervened: float
    effect: float


class WhatIfOut(BaseModel):
    model_id: str
    scenario: str
    window: tuple[int, int]
    rollout: tuple[int, int]
    n_runs: int
    seed: int
    learned: ProbabilityOut
    truth: ProbabilityOut | None = None
    trajectories: dict[str, dict[str, list[float]]]
    interval: dict[str, Any] | None = None


class BootstrapRequest(BaseModel):
    n_boot: int = Field(20, ge=2, le=200)
    fraction: float = Field(0.6, gt=0.1, le=1)


class BootstrapOut(BaseModel):
    id: str
    report: dict[str, Any]
    calibration: dict[str, Any]


class EdgeIn(BaseModel):
    source: str
    target: str
    lag: int = Field(0, ge=0, le=10)


class RefuteRequest(BaseModel):
    edges: list[EdgeIn] | None = Field(None, description="Default: every directed edge")
    num_simulations: int = Field(20, ge=2, le=200)


class RefuteOut(BaseModel):
    id: str
    counts: dict[str, int]
    edges: list[dict[str, Any]]


class DriftRequest(BaseModel):
    model_id: str
    seed: int | None = Field(None, ge=0, le=SEED_MAX)
    n_steps: int = Field(8640, ge=2880, le=40320)
    n_events: int = Field(24, ge=0, le=200)
    shift: str | None = Field(
        "cache_bypass_cpu_db", description="Regime shift name, or null for a control stream"
    )
    switch_at: int | None = Field(None, ge=1, description="Default: half the stream")
    min_relearn: int = Field(1440, ge=200)


class DriftOut(BaseModel):
    model_id: str
    shift: str | None
    switch_at: int | None
    report: dict[str, Any]


class RecommendRequest(BaseModel):
    model_id: str
    scenario: str
    seed: int | None = Field(None, ge=0, le=SEED_MAX)
    target: float = Field(0.05, gt=0, lt=1)
    n_runs: int = Field(20, ge=1, le=200)
    incident_seed: int | None = Field(
        None,
        ge=0,
        le=SEED_MAX,
        description="Jitter the scenario into a seeded incident (Intervention Court)",
    )
    detection_delay: int = Field(
        5, ge=1, le=600, description="Minutes after incident start when the decision is made"
    )
    compare_naive: bool = True
    judge: bool = Field(
        False,
        description="Evaluation only: also run both recommendations in the ground-truth "
        "simulator and return verdicts. Never used to make the recommendation.",
    )
    judge_runs: int = Field(30, ge=1, le=500)


class RecommendOut(BaseModel):
    model_id: str
    scenario: str
    incident: str
    window: tuple[int, int]
    decision_time: int
    causal: dict[str, Any]
    naive: dict[str, Any] | None = None
    verdicts: list[dict[str, Any]] | None = None
