from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SourceName = Literal["github", "hackernews", "arxiv", "huggingface", "labs"]
SignalStage = Literal["upstream", "opensource", "closed_lab"]
RunStatus = Literal["ok", "degraded", "error"]
PredictionStatus = Literal["open", "hit", "partial", "miss"]


class RadarItem(BaseModel):
    id: str
    source: SourceName
    external_id: str
    title: str
    url: str
    description: str = ""
    author: str = ""
    language: str | None = None
    published_at: str
    fetched_at: str
    raw_metrics: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    domain: str = "Theory & Algorithms"
    radar_score: float = 0.0
    velocity_score: float = 0.0
    reuse_score: float = 0.0
    anomaly_score: float = 0.0
    signal_stage: SignalStage = "opensource"
    anomaly_reason: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


class SourceRun(BaseModel):
    source: str
    status: RunStatus
    items_fetched: int = 0
    duration_ms: int = 0
    error: str | None = None
    ran_at: str


class HotspotTopic(BaseModel):
    tag: str
    count: int
    avg_score: float
    momentum_score: float
    sources: list[str] = Field(default_factory=list)
    cross_platform: bool = False


class DomainStat(BaseModel):
    domain: str
    count: int
    avg_score: float
    max_score: float
    top_item_title: str = ""
    top_item_url: str = ""
    top_tags: list[str] = Field(default_factory=list)


class HotspotsResponse(BaseModel):
    generated_at: str
    total_items: int
    domains: list[DomainStat] = Field(default_factory=list)
    topics: list[HotspotTopic] = Field(default_factory=list)
    resonant_topics: list[HotspotTopic] = Field(default_factory=list)
    fastest_rising: list[RadarItem] = Field(default_factory=list)


class TrendSnapshot(BaseModel):
    captured_at: str
    domains: dict[str, dict[str, Any]] = Field(default_factory=dict)


class RadarBrief(BaseModel):
    generated_at: str
    mode: Literal["heuristic", "llm"] = "heuristic"
    headline: str
    summary: str
    highlights: list[str] = Field(default_factory=list)


class Prediction(BaseModel):
    id: int
    title: str
    thesis: str
    timeframe: str = "3个月"
    due_date: str
    confidence: int = 70
    status: PredictionStatus = "open"
    review_notes: str = ""
    linked_item_id: str | None = None
    linked_item_title: str = ""
    linked_item_url: str = ""
    signal_reason: str = ""
    created_at: str
    reviewed_at: str | None = None


class PredictionCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    thesis: str = Field(..., min_length=4, max_length=1200)
    timeframe: str = Field(default="3个月")
    due_date: str | None = None
    confidence: int = Field(default=70, ge=1, le=100)
    linked_item_id: str | None = None
    linked_item_title: str = ""
    linked_item_url: str = ""
    signal_reason: str = ""


class PredictionUpdate(BaseModel):
    status: PredictionStatus | None = None
    review_notes: str | None = None
    confidence: int | None = Field(default=None, ge=1, le=100)
    thesis: str | None = None
