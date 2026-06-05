"""Pydantic request/response DTOs for the web console API."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

CardType = Literal["basic", "strategy"]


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


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    slug: str
    name: str


class BacktestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    metrics: dict
    ran_at: datetime


class CardSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    topic_id: UUID
    slug: str
    title: str
    card_type: CardType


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
