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
        s.scalars(select(KnowledgeDomain).order_by(KnowledgeDomain.sort_order, KnowledgeDomain.name))
    )


def get_domain(s: Session, domain_id: UUID) -> KnowledgeDomain | None:
    return s.get(KnowledgeDomain, domain_id)


def get_domain_by_slug(s: Session, slug: str) -> KnowledgeDomain | None:
    return s.scalars(select(KnowledgeDomain).where(KnowledgeDomain.slug == slug)).first()


def create_domain(s: Session, *, slug: str, name: str, description: str | None, sort_order: int) -> KnowledgeDomain:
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


def create_topic(s: Session, *, domain_id: UUID, slug: str, name: str, description: str | None, sort_order: int) -> KnowledgeTopic:
    t = KnowledgeTopic(domain_id=domain_id, slug=slug, name=name, description=description, sort_order=sort_order)
    s.add(t)
    return t


def delete_topic(s: Session, topic_id: UUID) -> None:
    t = s.get(KnowledgeTopic, topic_id)
    if t is not None:
        s.delete(t)
