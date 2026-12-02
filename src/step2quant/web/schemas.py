"""Pydantic request/response DTOs for the web console API."""
from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from step2quant.research.workflows import validate_report_brief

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


class ResearchReportCreate(BaseModel):
    report_type: str = Field(default="company_deep_dive", max_length=64)
    subject_name: str = Field(min_length=1, max_length=256)
    ticker: str | None = Field(default=None, max_length=32)
    market: str | None = Field(default=None, max_length=32)
    title: str | None = None
    brief: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_workflow_brief(self):
        validate_report_brief(self.report_type, self.brief)
        return self


class ResearchReportGenerate(BaseModel):
    selected_article_ids: list[UUID] = Field(default_factory=list)
    selected_cluster_ids: list[UUID] = Field(default_factory=list)
    selected_card_ids: list[UUID] = Field(default_factory=list)
    selected_event_ids: list[UUID] = Field(default_factory=list)
    user_notes: str | None = None


class ResearchAgentOutputOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    agent_key: str
    role: str
    source_project: str
    conclusion: str | None
    score: int | None
    confidence: str
    content_md: str
    structured: dict
    created_at: datetime


class ResearchEvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_type: str
    article_id: UUID | None
    cluster_id: UUID | None
    card_id: UUID | None
    event_id: UUID | None
    title: str
    url: str | None
    published_at: datetime | None
    retrieved_at: datetime | None
    claim: str
    metric_name: str | None
    metric_value: str | None
    metric_unit: str | None
    confidence: str


class ResearchAuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: str
    checks: dict
    notes: str | None
    created_at: datetime


class ResearchExportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    format: str
    file_path: str
    created_at: datetime


class ResearchReportSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    report_type: str
    subject_name: str
    ticker: str | None
    market: str | None
    title: str
    status: str
    recommendation: str | None
    confidence: str | None
    created_at: datetime
    updated_at: datetime


class ResearchReportDetail(ResearchReportSummary):
    brief: dict
    structured: dict
    body_md: str | None
    error: str | None
    generated_at: datetime | None
    agent_outputs: list[ResearchAgentOutputOut] = []
    evidence_items: list[ResearchEvidenceOut] = []
    audits: list[ResearchAuditOut] = []
    exports: list[ResearchExportOut] = []
