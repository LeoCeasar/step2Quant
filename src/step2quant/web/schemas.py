"""Pydantic request/response DTOs for the web console API."""
from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

CardType = str


# --- requests ---

class DomainCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    slug: str | None = Field(default=None, max_length=64)
    description: str | None = None
    sort_order: int = 0


class TopicCreate(BaseModel):
    domain_id: UUID
    name: str = Field(min_length=1, max_length=128)
    slug: str | None = Field(default=None, max_length=64)
    description: str | None = None
    sort_order: int = 0


class CardCreate(BaseModel):
    topic_id: UUID | None = None
    title: str = Field(min_length=1)
    body_md: str
    slug: str | None = Field(default=None, max_length=64)
    card_type: CardType = "basic"
    structured: dict = Field(default_factory=dict)
    sort_order: int = 0


class CardUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    body_md: str | None = None
    card_type: CardType | None = None
    structured: dict | None = None
    sort_order: int | None = None


class ArticleLinkCreate(BaseModel):
    article_id: UUID
    note: str | None = None


class StrategyLink(BaseModel):
    strategy_id: UUID | None = None


class EventAssetCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    market: str = Field(min_length=1, max_length=32)
    asset_name: str | None = None
    asset_class: str | None = Field(default=None, max_length=64)
    relationship: str | None = Field(default=None, max_length=64)
    metrics: dict = Field(default_factory=dict)


class MarketEventCreate(BaseModel):
    event_date: date
    end_date: date | None = None
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    event_type: str = Field(default="other", max_length=64)
    region: str | None = Field(default=None, max_length=64)
    asset_classes: list[str] = Field(default_factory=list)
    impact_direction: str = Field(default="unknown", max_length=32)
    regime_score: int = Field(default=0, ge=0, le=5)
    confidence: str = Field(default="medium", max_length=32)
    status: str = Field(default="candidate", max_length=32)
    source_urls: list[str] = Field(default_factory=list)
    notes: str | None = None
    assets: list[EventAssetCreate] = Field(default_factory=list)


# --- responses ---

class DomainOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    slug: str
    name: str
    description: str | None
    sort_order: int


class TopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    domain_id: UUID
    slug: str
    name: str
    description: str | None
    sort_order: int


class ArticleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_id: UUID
    title: str
    url: str
    published_at: datetime | None
    digest_sent_at: datetime | None
    ai_summary: str | None = None


class ArticleAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    language: str
    title_zh: str | None
    summary_zh: str | None
    category: str
    entities: list
    tickers: list
    asset_classes: list
    source_reliability_score: int
    market_sensitivity_score: int
    novelty_score: int
    persistence_score: int
    cross_source_confirmation_score: int
    asset_relevance_score: int
    timeliness_score: int
    final_signal_score: int
    confidence: str
    reasoning_zh: str | None
    score_breakdown: dict
    regime_candidate: bool


class SignalArticleOut(BaseModel):
    id: UUID
    source_id: UUID
    source_slug: str | None = None
    source_name: str | None = None
    title: str
    url: str
    published_at: datetime | None
    analysis: ArticleAnalysisOut | None = None


class RelatedArticleOut(SignalArticleOut):
    pass


class SignalClusterOut(BaseModel):
    id: UUID
    title: str
    summary_zh: str | None
    category: str
    asset_classes: list[str]
    tickers: list[str]
    final_signal_score: int
    article_count: int
    source_count: int
    first_seen_at: datetime
    last_seen_at: datetime
    representative_article: SignalArticleOut | None
    related_articles: list[RelatedArticleOut] = []
    regime_candidate: bool = False


class AssetSignalOut(BaseModel):
    id: UUID
    title: str
    summary_zh: str | None
    category: str
    asset_classes: list[str]
    tickers: list[str]
    final_signal_score: int
    article_count: int
    source_count: int
    last_seen_at: datetime
    representative_article: SignalArticleOut | None


class AssetEventOut(BaseModel):
    id: UUID
    event_date: date
    title: str
    summary: str
    event_type: str
    asset_classes: list[str]
    regime_score: int
    status: str
    source_urls: list[str]
    assets: list[EventAssetOut] = []


class AssetLensOut(BaseModel):
    symbol: str
    market: str | None = None
    signals: list[AssetSignalOut]
    events: list[AssetEventOut]


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    slug: str
    name: str
    source_type: str
    region: str | None
    asset_scope: list[str]
    reliability_weight: int
    legal_mode: str
    priority: int
    poll_interval_minutes: int


class BacktestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    metrics: dict
    ran_at: datetime


class CardTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    slug: str
    name: str
    description: str | None


class CardSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    topic_id: UUID
    slug: str
    title: str
    card_type: CardType
    updated_at: datetime


class CardPage(BaseModel):
    items: list[CardSummary]
    total: int
    limit: int
    offset: int


class CardDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    topic_id: UUID
    slug: str
    title: str
    body_md: str
    card_type: CardType
    structured: dict
    strategy_id: UUID | None
    created_at: datetime
    updated_at: datetime
    linked_articles: list[ArticleOut] = []
    backtests: list[BacktestOut] = []


class EventAssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    event_id: UUID
    symbol: str
    market: str
    asset_name: str | None
    asset_class: str | None
    relationship: str | None
    metrics: dict


class MarketEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    event_date: date
    end_date: date | None
    title: str
    summary: str
    event_type: str
    region: str | None
    asset_classes: list[str]
    impact_direction: str
    regime_score: int
    confidence: str
    status: str
    source_urls: list[str]
    notes: str | None
    created_at: datetime
    updated_at: datetime
    window_days: int = 1
    assets: list[EventAssetOut] = []


class EventTimelineGroup(BaseModel):
    period_start: date
    period_label: str
    events: list[MarketEventOut]


class EventCandidateEvidenceArticleOut(BaseModel):
    id: UUID
    title: str
    url: str


class EventCandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    cluster_id: UUID
    title: str
    summary: str
    event_type: str
    region: str | None
    asset_classes: list[str]
    impact_direction: str
    regime_score: int
    confidence: str
    evidence_article_ids: list[str]
    evidence_articles: list[EventCandidateEvidenceArticleOut] = []
    status: str
    created_at: datetime
    updated_at: datetime
