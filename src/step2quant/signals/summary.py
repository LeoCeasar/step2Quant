"""Lightweight full-coverage Chinese summaries for daily-feed articles."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Protocol

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from step2quant.core.models import Article, Source

log = structlog.get_logger()


class SummaryClient(Protocol):
    def summarize_article(self, payload: dict) -> str: ...


def _payload(article: Article, source: Source | None) -> dict:
    return {
        "title": article.title,
        "url": article.url,
        "source": source.name if source is not None else None,
        "raw_meta": article.raw_meta,
    }


def summarize_pending_articles(
    session: Session,
    client: SummaryClient,
    *,
    limit: int = 100,
    max_age_days: int = 7,
) -> int:
    cutoff = datetime.now(UTC) - timedelta(days=max_age_days)
    stmt = (
        select(Article, Source)
        .join(Source, Source.id == Article.source_id)
        .where(Article.ai_summary.is_(None), Article.fetched_at >= cutoff)
        .order_by(Article.published_at.desc().nullslast(), Article.fetched_at.desc())
        .limit(limit)
    )

    processed = 0
    for article, source in session.execute(stmt):
        try:
            summary = client.summarize_article(_payload(article, source)).strip()
        except Exception as exc:
            log.warning(
                "article_summary_failed",
                article_id=str(article.id),
                source=source.slug,
                error=f"{type(exc).__name__}: {exc}",
            )
            continue
        if not summary:
            continue
        article.ai_summary = summary
        article.ai_summary_at = datetime.now(UTC)
        processed += 1
    return processed
