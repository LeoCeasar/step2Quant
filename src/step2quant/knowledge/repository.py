"""Pure SQLAlchemy queries for the knowledge base. No business logic, no HTTP."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from step2quant.core.models import (
    Article,
    Backtest,
    CardArticleLink,
    KnowledgeCard,
    KnowledgeCardType,
    KnowledgeDomain,
    KnowledgeTopic,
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
    s: Session, *, domain_id: UUID, slug: str, name: str, description: str | None, sort_order: int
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

def list_cards_for_topic(
    s: Session, topic_id: UUID, *, limit: int | None = None, offset: int = 0
) -> list[KnowledgeCard]:
    stmt = (
        select(KnowledgeCard)
        .where(KnowledgeCard.topic_id == topic_id)
        .order_by(KnowledgeCard.sort_order, KnowledgeCard.title)
    )
    if limit is not None:
        stmt = stmt.limit(limit).offset(offset)
    return list(s.scalars(stmt))


def count_cards_for_topic(s: Session, topic_id: UUID) -> int:
    return s.scalar(
        select(func.count()).select_from(KnowledgeCard).where(KnowledgeCard.topic_id == topic_id)
    ) or 0


def list_cards_for_domain(
    s: Session, domain_id: UUID, *, limit: int | None = None, offset: int = 0
) -> list[KnowledgeCard]:
    stmt = (
        select(KnowledgeCard)
        .join(KnowledgeTopic, KnowledgeTopic.id == KnowledgeCard.topic_id)
        .where(KnowledgeTopic.domain_id == domain_id)
        .order_by(KnowledgeCard.updated_at.desc(), KnowledgeCard.title)
    )
    if limit is not None:
        stmt = stmt.limit(limit).offset(offset)
    return list(s.scalars(stmt))


def count_cards_for_domain(s: Session, domain_id: UUID) -> int:
    return s.scalar(
        select(func.count())
        .select_from(KnowledgeCard)
        .join(KnowledgeTopic, KnowledgeTopic.id == KnowledgeCard.topic_id)
        .where(KnowledgeTopic.domain_id == domain_id)
    ) or 0


def list_cards_by_updated_at(
    s: Session, *, limit: int | None = None, offset: int = 0
) -> list[KnowledgeCard]:
    stmt = select(KnowledgeCard).order_by(
        KnowledgeCard.updated_at.desc(),
        KnowledgeCard.title,
    )
    if limit is not None:
        stmt = stmt.limit(limit).offset(offset)
    return list(s.scalars(stmt))


def count_cards(s: Session) -> int:
    return s.scalar(select(func.count()).select_from(KnowledgeCard)) or 0


def get_card(s: Session, card_id: UUID) -> KnowledgeCard | None:
    return s.get(KnowledgeCard, card_id)


def create_card(
    s: Session, *, topic_id: UUID, slug: str, title: str, body_md: str,
    card_type: str, structured: dict, sort_order: int,
) -> KnowledgeCard:
    c = KnowledgeCard(
        topic_id=topic_id, slug=slug, title=title, body_md=body_md,
        card_type=card_type, structured=structured, sort_order=sort_order,
    )
    s.add(c)
    return c


def delete_card(s: Session, card_id: UUID) -> None:
    c = s.get(KnowledgeCard, card_id)
    if c is not None:
        s.delete(c)


def search_cards(
    s: Session, q: str, *, limit: int | None = None, offset: int = 0
) -> list[KnowledgeCard]:
    like = f"%{q}%"
    stmt = (
        select(KnowledgeCard)
        .where(or_(KnowledgeCard.title.ilike(like), KnowledgeCard.body_md.ilike(like)))
        .order_by(KnowledgeCard.title)
    )
    if limit is not None:
        stmt = stmt.limit(limit).offset(offset)
    return list(s.scalars(stmt))


def count_search_cards(s: Session, q: str) -> int:
    like = f"%{q}%"
    return s.scalar(
        select(func.count())
        .select_from(KnowledgeCard)
        .where(or_(KnowledgeCard.title.ilike(like), KnowledgeCard.body_md.ilike(like)))
    ) or 0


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


# --- shared read (knowledge link validation + feed article detail) ---

def get_article(s: Session, article_id: UUID) -> Article | None:
    return s.get(Article, article_id)


# --- card types ---

def list_card_types(s: Session) -> list[KnowledgeCardType]:
    return list(
        s.scalars(
            select(KnowledgeCardType).order_by(KnowledgeCardType.sort_order, KnowledgeCardType.name)
        )
    )


def get_card_type_by_slug(s: Session, slug: str) -> KnowledgeCardType | None:
    return s.scalars(select(KnowledgeCardType).where(KnowledgeCardType.slug == slug)).first()


def create_card_type(
    s: Session, *, slug: str, name: str, description: str | None, sort_order: int
) -> KnowledgeCardType:
    ct = KnowledgeCardType(slug=slug, name=name, description=description, sort_order=sort_order)
    s.add(ct)
    return ct
