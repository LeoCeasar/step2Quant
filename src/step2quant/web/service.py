"""Business logic for the web console: slug derivation, validation, assembly.

Depends only on `core/` and the sibling repository module. Never imports `pipeline/`.
"""
from __future__ import annotations

import hashlib
import re
from uuid import UUID

from sqlalchemy.orm import Session

from step2quant.core.models import KnowledgeCard, KnowledgeDomain, KnowledgeTopic
from step2quant.web import repository as repo
from step2quant.web.errors import ConflictError, NotFoundError
from step2quant.web.schemas import (
    ArticleOut,
    BacktestOut,
    CardCreate,
    CardDetail,
    CardUpdate,
    DomainCreate,
    TopicCreate,
)

# Collapse any run of non-word chars (and underscores) to a single hyphen.
# `\W` is Unicode-aware for str patterns, so CJK letters/digits are PRESERVED —
# important for this Chinese-first knowledge base (e.g. "基础知识" stays readable).
_SLUG_RE = re.compile(r"[\W_]+")


def slugify(text: str) -> str:
    """Readable slug keeping Unicode word chars; hash fallback only when nothing survives."""
    lowered = text.strip().lower()
    slug = _SLUG_RE.sub("-", lowered).strip("-")
    if not slug:
        slug = "x-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    return slug[:64].strip("-")


# --- domains ---

def create_domain(s: Session, payload: DomainCreate) -> KnowledgeDomain:
    slug = payload.slug or slugify(payload.name)
    if repo.get_domain_by_slug(s, slug) is not None:
        raise ConflictError(f"domain slug already exists: {slug}")
    return repo.create_domain(
        s,
        slug=slug,
        name=payload.name,
        description=payload.description,
        sort_order=payload.sort_order,
    )


# --- topics ---

def create_topic(s: Session, payload: TopicCreate) -> KnowledgeTopic:
    if repo.get_domain(s, payload.domain_id) is None:
        raise NotFoundError(f"domain not found: {payload.domain_id}")
    slug = payload.slug or slugify(payload.name)
    existing = [t for t in repo.list_topics_for_domain(s, payload.domain_id) if t.slug == slug]
    if existing:
        raise ConflictError(f"topic slug already exists in domain: {slug}")
    return repo.create_topic(
        s,
        domain_id=payload.domain_id,
        slug=slug,
        name=payload.name,
        description=payload.description,
        sort_order=payload.sort_order,
    )


# --- cards ---

def create_card(s: Session, payload: CardCreate) -> KnowledgeCard:
    if payload.topic_id is None or repo.get_topic(s, payload.topic_id) is None:
        raise NotFoundError(f"topic not found: {payload.topic_id}")
    slug = payload.slug or slugify(payload.title)
    existing = [c for c in repo.list_cards_for_topic(s, payload.topic_id) if c.slug == slug]
    if existing:
        raise ConflictError(f"card slug already exists in topic: {slug}")
    return repo.create_card(
        s,
        topic_id=payload.topic_id,
        slug=slug,
        title=payload.title,
        body_md=payload.body_md,
        card_type=payload.card_type,
        structured=payload.structured,
        sort_order=payload.sort_order,
    )


def update_card(s: Session, card_id: UUID, payload: CardUpdate) -> KnowledgeCard:
    card = repo.get_card(s, card_id)
    if card is None:
        raise NotFoundError(f"card not found: {card_id}")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(card, key, value)
    return card


def set_card_strategy(s: Session, card_id: UUID, strategy_id: UUID | None) -> None:
    if repo.get_card(s, card_id) is None:
        raise NotFoundError(f"card not found: {card_id}")
    repo.set_card_strategy(s, card_id, strategy_id)


def add_article_link(s: Session, card_id: UUID, article_id: UUID, note: str | None) -> None:
    if repo.get_card(s, card_id) is None:
        raise NotFoundError(f"card not found: {card_id}")
    if repo.get_article(s, article_id) is None:
        raise NotFoundError(f"article not found: {article_id}")
    repo.add_article_link(s, card_id=card_id, article_id=article_id, note=note)


def get_card_detail(s: Session, card_id: UUID) -> CardDetail:
    card = repo.get_card(s, card_id)
    if card is None:
        raise NotFoundError(f"card not found: {card_id}")
    articles = [ArticleOut.model_validate(a) for a in repo.list_article_links(s, card_id)]
    backtests: list[BacktestOut] = []
    if card.strategy_id is not None:
        backtests = [
            BacktestOut.model_validate(b)
            for b in repo.list_backtests_for_strategy(s, card.strategy_id)
        ]
    detail = CardDetail.model_validate(card)
    detail.linked_articles = articles
    detail.backtests = backtests
    return detail
