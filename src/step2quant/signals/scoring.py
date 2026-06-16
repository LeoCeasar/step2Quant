"""Deterministic pre-scoring for deciding which articles deserve AI analysis."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from step2quant.core.models import Article, Source

OFFICIAL_SOURCE_HINTS = {
    "sec",
    "fed",
    "federal reserve",
    "treasury",
    "cftc",
    "federal register",
    "hkex",
    "sfc",
    "hkma",
    "csrc",
    "pboc",
}

MARKET_SENSITIVE_KEYWORDS = {
    "approval",
    "approve",
    "approved",
    "ban",
    "lawsuit",
    "sue",
    "regulation",
    "regulatory",
    "etf",
    "rate",
    "sanction",
    "tariff",
    "merger",
    "guidance",
    "earnings",
    "default",
}


@dataclass(frozen=True)
class ScoreBreakdown:
    source_reliability_score: int
    market_sensitivity_score: int
    novelty_score: int
    persistence_score: int
    cross_source_confirmation_score: int
    asset_relevance_score: int
    timeliness_score: int


def score_article_heuristic(
    article: Article,
    source: Source,
    *,
    related_count: int = 0,
    now: datetime | None = None,
) -> ScoreBreakdown:
    now = now or datetime.now(UTC)
    title = article.title.casefold()
    source_text = f"{source.slug} {source.name}".casefold()
    keyword_hits = sum(1 for keyword in MARKET_SENSITIVE_KEYWORDS if keyword in title)

    source_reliability = 8 if any(hint in source_text for hint in OFFICIAL_SOURCE_HINTS) else 5
    market_sensitivity = _clamp(2 + keyword_hits * 2)
    novelty = 6 if keyword_hits else 4
    persistence = (
        7 if _has_any(title, {"regulation", "regulatory", "approval", "ban", "etf"}) else 4
    )
    confirmation = _clamp(related_count * 2)
    asset_relevance = (
        7 if _has_any(title, {"bitcoin", "btc", "crypto", "stock", "equity", "fed"}) else 4
    )
    timeliness = _timeliness_score(article, now)

    return ScoreBreakdown(
        source_reliability_score=source_reliability,
        market_sensitivity_score=market_sensitivity,
        novelty_score=novelty,
        persistence_score=persistence,
        cross_source_confirmation_score=confirmation,
        asset_relevance_score=asset_relevance,
        timeliness_score=timeliness,
    )


def final_signal_score(breakdown: ScoreBreakdown) -> int:
    weighted = (
        0.25 * breakdown.source_reliability_score
        + 0.20 * breakdown.market_sensitivity_score
        + 0.15 * breakdown.novelty_score
        + 0.15 * breakdown.persistence_score
        + 0.10 * breakdown.cross_source_confirmation_score
        + 0.10 * breakdown.asset_relevance_score
        + 0.05 * breakdown.timeliness_score
    )
    return _clamp(round(weighted))


def score_pending_articles(s: Session, *, limit: int = 100) -> int:
    from step2quant.core.models import ArticleAnalysis

    stmt = (
        select(Article, Source)
        .join(Source, Source.id == Article.source_id)
        .outerjoin(ArticleAnalysis, ArticleAnalysis.article_id == Article.id)
        .where(ArticleAnalysis.id.is_(None))
        .order_by(Article.published_at.desc().nullslast(), Article.fetched_at.desc())
        .limit(limit)
    )
    count = 0
    for article, source in s.execute(stmt):
        breakdown = score_article_heuristic(article, source)
        article.raw_meta = {
            **(article.raw_meta or {}),
            "heuristic_signal": {
                **breakdown.__dict__,
                "final_signal_score": final_signal_score(breakdown),
            },
        }
        count += 1
    return count


def _timeliness_score(article: Article, now: datetime) -> int:
    value = article.published_at or article.fetched_at
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    age_hours = max((now - value).total_seconds() / 3600, 0)
    if age_hours <= 6:
        return 10
    if age_hours <= 24:
        return 8
    if age_hours <= 72:
        return 5
    if age_hours <= 168:
        return 3
    return 1


def _has_any(text: str, words: set[str]) -> bool:
    return any(word in text for word in words)


def _clamp(value: int) -> int:
    return max(0, min(10, value))
