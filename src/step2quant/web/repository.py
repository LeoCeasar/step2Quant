"""Pure SQLAlchemy queries for the web console. No business logic, no HTTP."""
from __future__ import annotations

from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from step2quant.core.models import (
    Article,
    Backtest,
    CardArticleLink,
    KnowledgeCard,
    KnowledgeDomain,
    KnowledgeTopic,
    Source,
)

# --- domains ---

def list_domains(s: Session) -> list[KnowledgeDomain]:
    return list(
        s.scalars(
            select(KnowledgeDomain).order_by(KnowledgeDomain.sort_order, KnowledgeDomain.name)
        )
    )


def get_domain(s: Session, domain_id: UUID) -> KnowledgeDomain | None:
    return s.get(KnowledgeDomain, domain_id)


def get_domain_by_slug(s: Session, slug: str) -> KnowledgeDomain | None:
    return s.scalars(select(KnowledgeDomain).where(KnowledgeDomain.slug == slug)).first()


def create_domain(
    s: Session, *, slug: str, name: str, description: str | None, sort_order: int
) -> KnowledgeDomain:
    d = KnowledgeDomain(slug=slug, name=name, description=description, sort_order=sort_order)
    s.add(d)
    return d


def delete_domain(s: Session, domain_id: UUID) -> None:
    d = s.get(KnowledgeDomain, domain_id)
    if d is not None:
        s.delete(d)


# --- topics ---

def list_topics_for_domain(s: Session, domain_id: UUID) -> list[KnowledgeTopic]:
    return list(
        s.scalars(
            select(KnowledgeTopic)
            .where(KnowledgeTopic.domain_id == domain_id)
            .order_by(KnowledgeTopic.sort_order, KnowledgeTopic.name)
        )
    )


def get_topic(s: Session, topic_id: UUID) -> KnowledgeTopic | None:
    return s.get(KnowledgeTopic, topic_id)


def create_topic(
    s: Session,
    *,
    domain_id: UUID,
    slug: str,
    name: str,
    description: str | None,
    sort_order: int,
) -> KnowledgeTopic:
    t = KnowledgeTopic(
        domain_id=domain_id, slug=slug, name=name, description=description, sort_order=sort_order
    )
    s.add(t)
    return t


def delete_topic(s: Session, topic_id: UUID) -> None:
    t = s.get(KnowledgeTopic, topic_id)
    if t is not None:
        s.delete(t)


# --- cards ---

def list_cards_for_topic(s: Session, topic_id: UUID) -> list[KnowledgeCard]:
    return list(
        s.scalars(
            select(KnowledgeCard)
            .where(KnowledgeCard.topic_id == topic_id)
            .order_by(KnowledgeCard.sort_order, KnowledgeCard.title)
        )
    )


def get_card(s: Session, card_id: UUID) -> KnowledgeCard | None:
    return s.get(KnowledgeCard, card_id)


def create_card(
    s: Session,
    *,
    topic_id: UUID,
    slug: str,
    title: str,
    body_md: str,
    card_type: str,
    structured: dict,
    sort_order: int,
) -> KnowledgeCard:
    c = KnowledgeCard(
        topic_id=topic_id,
        slug=slug,
        title=title,
        body_md=body_md,
        card_type=card_type,
        structured=structured,
        sort_order=sort_order,
    )
    s.add(c)
    return c


def delete_card(s: Session, card_id: UUID) -> None:
    c = s.get(KnowledgeCard, card_id)
    if c is not None:
        s.delete(c)


def search_cards(s: Session, q: str) -> list[KnowledgeCard]:
    like = f"%{q}%"
    return list(
        s.scalars(
            select(KnowledgeCard)
            .where(or_(KnowledgeCard.title.ilike(like), KnowledgeCard.body_md.ilike(like)))
            .order_by(KnowledgeCard.title)
        )
    )


# --- card <-> article links ---

def add_article_link(s: Session, *, card_id: UUID, article_id: UUID, note: str | None) -> None:
    s.add(CardArticleLink(card_id=card_id, article_id=article_id, note=note))


def remove_article_link(s: Session, *, card_id: UUID, article_id: UUID) -> None:
    link = s.get(CardArticleLink, {"card_id": card_id, "article_id": article_id})
    if link is not None:
        s.delete(link)


def list_article_links(s: Session, card_id: UUID) -> list[Article]:
    return list(
        s.scalars(
            select(Article)
            .join(CardArticleLink, CardArticleLink.article_id == Article.id)
            .where(CardArticleLink.card_id == card_id)
            .order_by(Article.published_at.desc().nullslast())
        )
    )


# --- card <-> strategy ---

def set_card_strategy(s: Session, card_id: UUID, strategy_id: UUID | None) -> None:
    c = s.get(KnowledgeCard, card_id)
    if c is not None:
        c.strategy_id = strategy_id


def list_backtests_for_strategy(s: Session, strategy_id: UUID) -> list[Backtest]:
    return list(
        s.scalars(
            select(Backtest)
            .where(Backtest.strategy_id == strategy_id)
            .order_by(Backtest.ran_at.desc())
        )
    )


# --- feed (read-only) ---

def list_sources(s: Session) -> list[Source]:
    return list(s.scalars(select(Source).order_by(Source.name)))


def get_article(s: Session, article_id: UUID) -> Article | None:
    return s.get(Article, article_id)


def list_articles(
    s: Session,
    *,
    on_date: date | None,
    source_slug: str | None,
    q: str | None,
    limit: int,
    offset: int,
) -> list[Article]:
    stmt = select(Article)
    if on_date is not None:
        start = datetime.combine(on_date, time.min)
        end = datetime.combine(on_date, time.max)
        stmt = stmt.where(Article.published_at >= start, Article.published_at <= end)
    if source_slug is not None:
        stmt = stmt.join(Source, Source.id == Article.source_id).where(Source.slug == source_slug)
    if q:
        stmt = stmt.where(Article.title.ilike(f"%{q}%"))
    stmt = stmt.order_by(Article.published_at.desc().nullslast(), Article.fetched_at.desc())
    stmt = stmt.limit(limit).offset(offset)
    return list(s.scalars(stmt))
