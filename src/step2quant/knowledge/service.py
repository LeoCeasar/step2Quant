"""Business logic for the knowledge base: slug derivation, validation, assembly.

Depends only on `core/` and the sibling repository module. No web/Pydantic deps.
"""
from __future__ import annotations

import hashlib
import re
from uuid import UUID

from sqlalchemy.orm import Session

from step2quant.core.models import KnowledgeCard, KnowledgeCardType, KnowledgeDomain, KnowledgeTopic
from step2quant.knowledge import repository as repo
from step2quant.knowledge.errors import ConflictError, NotFoundError, ValidationError

# Collapse runs of non-word chars (and underscores) to a hyphen. `\W` is Unicode-aware
# for str patterns, so CJK letters/digits are PRESERVED (Chinese-first knowledge base).
_SLUG_RE = re.compile(r"[\W_]+")
DEFAULT_CARD_TYPES = [("basic", "Basic", 0), ("strategy", "Strategy", 1)]


def slugify(text: str) -> str:
    lowered = text.strip().lower()
    slug = _SLUG_RE.sub("-", lowered).strip("-")
    if not slug:
        slug = "x-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    return slug[:64].strip("-")


def create_domain(
    s: Session, *, name: str, slug: str | None = None, description: str | None = None,
    sort_order: int = 0,
) -> KnowledgeDomain:
    slug = slug or slugify(name)
    if repo.get_domain_by_slug(s, slug) is not None:
        raise ConflictError(f"domain slug already exists: {slug}")
    return repo.create_domain(
        s, slug=slug, name=name, description=description, sort_order=sort_order
    )


def create_topic(
    s: Session, *, domain_id: UUID, name: str, slug: str | None = None,
    description: str | None = None, sort_order: int = 0,
) -> KnowledgeTopic:
    if repo.get_domain(s, domain_id) is None:
        raise NotFoundError(f"domain not found: {domain_id}")
    slug = slug or slugify(name)
    if any(t.slug == slug for t in repo.list_topics_for_domain(s, domain_id)):
        raise ConflictError(f"topic slug already exists in domain: {slug}")
    return repo.create_topic(
        s, domain_id=domain_id, slug=slug, name=name, description=description, sort_order=sort_order
    )


def create_card(
    s: Session, *, topic_id: UUID, title: str, body_md: str, slug: str | None = None,
    card_type: str = "basic", structured: dict | None = None, sort_order: int = 0,
) -> KnowledgeCard:
    if repo.get_topic(s, topic_id) is None:
        raise NotFoundError(f"topic not found: {topic_id}")
    _validate_card_type(s, card_type)
    slug = slug or slugify(title)
    if any(c.slug == slug for c in repo.list_cards_for_topic(s, topic_id)):
        raise ConflictError(f"card slug already exists in topic: {slug}")
    return repo.create_card(
        s, topic_id=topic_id, slug=slug, title=title, body_md=body_md,
        card_type=card_type, structured=structured or {}, sort_order=sort_order,
    )


def update_card(s: Session, card_id: UUID, *, fields: dict) -> KnowledgeCard:
    card = repo.get_card(s, card_id)
    if card is None:
        raise NotFoundError(f"card not found: {card_id}")
    if "card_type" in fields and fields["card_type"] is not None:
        _validate_card_type(s, fields["card_type"])
    for key, value in fields.items():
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


def list_card_types(s: Session) -> list[KnowledgeCardType]:
    return repo.list_card_types(s)


def create_card_type(
    s: Session, *, slug: str, name: str, description: str | None = None, sort_order: int = 0
) -> KnowledgeCardType:
    if repo.get_card_type_by_slug(s, slug) is not None:
        raise ConflictError(f"card type already exists: {slug}")
    return repo.create_card_type(
        s, slug=slug, name=name, description=description, sort_order=sort_order
    )


def seed_default_card_types(s: Session) -> None:
    """Insert built-in card types if absent. Idempotent."""
    for slug, name, sort_order in DEFAULT_CARD_TYPES:
        if repo.get_card_type_by_slug(s, slug) is None:
            repo.create_card_type(s, slug=slug, name=name, description=None, sort_order=sort_order)


def upsert_domain(
    s: Session, *, name: str, slug: str | None = None, description: str | None = None,
    sort_order: int = 0,
) -> tuple[KnowledgeDomain, bool]:
    slug = slug or slugify(name)
    existing = repo.get_domain_by_slug(s, slug)
    if existing is None:
        return repo.create_domain(
            s, slug=slug, name=name, description=description, sort_order=sort_order
        ), True
    existing.name = name
    existing.description = description
    existing.sort_order = sort_order
    return existing, False


def upsert_topic(
    s: Session, *, domain_id: UUID, name: str, slug: str | None = None,
    description: str | None = None, sort_order: int = 0,
) -> tuple[KnowledgeTopic, bool]:
    if repo.get_domain(s, domain_id) is None:
        raise NotFoundError(f"domain not found: {domain_id}")
    slug = slug or slugify(name)
    existing = next((t for t in repo.list_topics_for_domain(s, domain_id) if t.slug == slug), None)
    if existing is None:
        return repo.create_topic(
            s, domain_id=domain_id, slug=slug, name=name, description=description,
            sort_order=sort_order,
        ), True
    existing.name = name
    existing.description = description
    existing.sort_order = sort_order
    return existing, False


def upsert_card(
    s: Session, *, topic_id: UUID, title: str, body_md: str, slug: str | None = None,
    card_type: str = "basic", structured: dict | None = None, sort_order: int = 0,
) -> tuple[KnowledgeCard, bool]:
    if repo.get_topic(s, topic_id) is None:
        raise NotFoundError(f"topic not found: {topic_id}")
    _validate_card_type(s, card_type)
    slug = slug or slugify(title)
    existing = next((c for c in repo.list_cards_for_topic(s, topic_id) if c.slug == slug), None)
    if existing is None:
        return repo.create_card(
            s, topic_id=topic_id, slug=slug, title=title, body_md=body_md,
            card_type=card_type, structured=structured or {}, sort_order=sort_order,
        ), True
    existing.title = title
    existing.body_md = body_md
    existing.card_type = card_type
    existing.structured = structured or {}
    existing.sort_order = sort_order
    return existing, False


def _validate_card_type(s: Session, card_type: str) -> None:
    if repo.get_card_type_by_slug(s, card_type) is None:
        raise ValidationError(f"unknown card_type: {card_type} - run `type add` first")
