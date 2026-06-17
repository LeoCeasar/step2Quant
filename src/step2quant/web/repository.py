"""Pure SQLAlchemy queries for the web console. No HTTP."""
from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from step2quant.core.models import (
    Article,
    ArticleAnalysis,
    ArticleAssetLink,
    EventAsset,
    EventCandidate,
    MarketEvent,
    NewsCluster,
    NewsClusterArticle,
    Source,
)


def list_sources(s: Session) -> list[Source]:
    return list(s.scalars(select(Source).order_by(Source.name)))


def list_articles(
    s: Session, *, on_date: date | None, source_slug: str | None, q: str | None,
    limit: int, offset: int,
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


def list_signal_clusters(
    s: Session,
    *,
    min_score: int | None,
    category: str | None,
    asset_class: str | None,
    ticker: str | None,
    regime_candidate: bool | None,
    limit: int,
    offset: int,
) -> list[NewsCluster]:
    stmt = (
        select(NewsCluster)
        .options(selectinload(NewsCluster.representative_article).selectinload(Article.source))
        .outerjoin(
            ArticleAnalysis,
            ArticleAnalysis.article_id == NewsCluster.representative_article_id,
        )
    )
    if min_score is not None:
        stmt = stmt.where(NewsCluster.final_signal_score >= min_score)
    if category:
        stmt = stmt.where(NewsCluster.category == category)
    if asset_class:
        stmt = stmt.where(NewsCluster.asset_classes.contains([asset_class]))
    if ticker:
        stmt = stmt.where(NewsCluster.tickers.contains([ticker.upper()]))
    if regime_candidate is not None:
        stmt = stmt.where(ArticleAnalysis.regime_candidate.is_(regime_candidate))
    stmt = stmt.order_by(
        NewsCluster.final_signal_score.desc(),
        NewsCluster.last_seen_at.desc(),
    )
    stmt = stmt.limit(limit).offset(offset)
    return list(s.scalars(stmt))


def list_asset_signal_clusters(
    s: Session,
    *,
    symbol: str,
    market: str | None,
    limit: int,
) -> list[NewsCluster]:
    stmt = (
        select(NewsCluster)
        .join(NewsClusterArticle, NewsClusterArticle.cluster_id == NewsCluster.id)
        .join(ArticleAssetLink, ArticleAssetLink.article_id == NewsClusterArticle.article_id)
        .options(selectinload(NewsCluster.representative_article).selectinload(Article.source))
        .where(ArticleAssetLink.symbol == symbol.upper())
        .order_by(NewsCluster.final_signal_score.desc(), NewsCluster.last_seen_at.desc())
        .limit(limit * 3)
    )
    if market:
        stmt = stmt.where(ArticleAssetLink.market == market.upper())

    clusters: list[NewsCluster] = []
    seen = set()
    for cluster in s.scalars(stmt):
        if cluster.id in seen:
            continue
        seen.add(cluster.id)
        clusters.append(cluster)
        if len(clusters) >= limit:
            break
    return clusters


def get_signal_cluster(s: Session, cluster_id) -> NewsCluster | None:
    return s.scalars(
        select(NewsCluster)
        .options(selectinload(NewsCluster.representative_article).selectinload(Article.source))
        .where(NewsCluster.id == cluster_id)
    ).first()


def get_article_analysis(s: Session, article_id) -> ArticleAnalysis | None:
    return s.scalars(
        select(ArticleAnalysis).where(ArticleAnalysis.article_id == article_id)
    ).first()


def get_article_analyses(s: Session, article_ids) -> dict:
    ids = [article_id for article_id in article_ids if article_id is not None]
    if not ids:
        return {}
    rows = s.scalars(select(ArticleAnalysis).where(ArticleAnalysis.article_id.in_(ids)))
    return {row.article_id: row for row in rows}


def list_cluster_related_articles(
    s: Session, cluster_id, representative_article_id
) -> list[Article]:
    stmt = (
        select(Article)
        .join(NewsClusterArticle, NewsClusterArticle.article_id == Article.id)
        .options(selectinload(Article.source))
        .where(NewsClusterArticle.cluster_id == cluster_id)
    )
    if representative_article_id is not None:
        stmt = stmt.where(Article.id != representative_article_id)
    stmt = stmt.order_by(Article.published_at.desc().nullslast(), Article.fetched_at.desc())
    return list(s.scalars(stmt))


def create_market_event(s: Session, payload) -> MarketEvent:
    event = MarketEvent(
        event_date=payload.event_date,
        end_date=payload.end_date,
        title=payload.title,
        summary=payload.summary,
        event_type=payload.event_type,
        region=payload.region,
        asset_classes=payload.asset_classes,
        impact_direction=payload.impact_direction,
        regime_score=payload.regime_score,
        confidence=payload.confidence,
        status=payload.status,
        source_urls=payload.source_urls,
        notes=payload.notes,
    )
    event.assets = [
        EventAsset(
            symbol=asset.symbol,
            market=asset.market,
            asset_name=asset.asset_name,
            asset_class=asset.asset_class,
            relationship=asset.relationship,
            metrics=asset.metrics,
        )
        for asset in payload.assets
    ]
    s.add(event)
    return event


def get_market_event(s: Session, event_id) -> MarketEvent | None:
    return s.scalars(
        select(MarketEvent)
        .options(selectinload(MarketEvent.assets))
        .where(MarketEvent.id == event_id)
    ).first()


def list_market_events(
    s: Session,
    *,
    asset_class: str | None,
    event_type: str | None,
    status: str | None,
    min_regime_score: int | None,
    short_window_only: bool,
    max_window_days: int,
    limit: int,
) -> list[MarketEvent]:
    stmt = select(MarketEvent).options(selectinload(MarketEvent.assets))
    if asset_class:
        stmt = stmt.where(MarketEvent.asset_classes.contains([asset_class]))
    if event_type:
        stmt = stmt.where(MarketEvent.event_type == event_type)
    if status:
        stmt = stmt.where(MarketEvent.status == status)
    if min_regime_score is not None:
        stmt = stmt.where(MarketEvent.regime_score >= min_regime_score)
    stmt = stmt.order_by(MarketEvent.event_date.desc(), MarketEvent.created_at.desc()).limit(limit)
    rows = list(s.scalars(stmt))
    if short_window_only:
        rows = [event for event in rows if event_window_days(event) <= max_window_days]
    return rows


def list_asset_market_events(
    s: Session,
    *,
    symbol: str,
    market: str | None,
    limit: int,
) -> list[MarketEvent]:
    stmt = (
        select(MarketEvent)
        .join(EventAsset, EventAsset.event_id == MarketEvent.id)
        .options(selectinload(MarketEvent.assets))
        .where(EventAsset.symbol == symbol.upper())
        .order_by(MarketEvent.event_date.desc(), MarketEvent.created_at.desc())
        .limit(limit)
    )
    if market:
        stmt = stmt.where(EventAsset.market == market.upper())
    return list(s.scalars(stmt))


def event_window_days(event: MarketEvent) -> int:
    end_date = event.end_date or event.event_date
    return max((end_date - event.event_date).days + 1, 1)


def create_event_candidate_from_cluster(s: Session, cluster_id) -> EventCandidate | None:
    cluster = get_signal_cluster(s, cluster_id)
    if cluster is None:
        return None
    existing = s.scalars(
        select(EventCandidate)
        .where(
            EventCandidate.cluster_id == cluster.id,
            EventCandidate.status.in_(["candidate", "confirmed"]),
        )
        .order_by(EventCandidate.created_at.desc())
        .limit(1)
    ).first()
    if existing is not None:
        return existing

    evidence = [
        str(article.id)
        for article in list_cluster_related_articles(s, cluster.id, None)
    ]
    score = min(max(round(cluster.final_signal_score / 2), 0), 5)
    candidate = EventCandidate(
        cluster_id=cluster.id,
        title=cluster.title,
        summary=cluster.summary_zh or cluster.title,
        event_type=cluster.category,
        asset_classes=cluster.asset_classes,
        impact_direction="unknown",
        regime_score=score,
        confidence="medium" if cluster.final_signal_score < 8 else "high",
        evidence_article_ids=evidence,
        status="candidate",
    )
    s.add(candidate)
    return candidate


def list_event_candidates(s: Session, *, status: str | None = None) -> list[EventCandidate]:
    stmt = select(EventCandidate)
    if status:
        stmt = stmt.where(EventCandidate.status == status)
    stmt = stmt.order_by(EventCandidate.created_at.desc())
    return list(s.scalars(stmt))


def get_event_candidate(s: Session, candidate_id) -> EventCandidate | None:
    return s.get(EventCandidate, candidate_id)


def dismiss_event_candidate(s: Session, candidate_id) -> EventCandidate | None:
    candidate = get_event_candidate(s, candidate_id)
    if candidate is None:
        return None
    candidate.status = "dismissed"
    return candidate


def confirm_event_candidate(s: Session, candidate_id) -> tuple[EventCandidate, MarketEvent] | None:
    candidate = get_event_candidate(s, candidate_id)
    if candidate is None:
        return None
    cluster = get_signal_cluster(s, candidate.cluster_id)
    event_date = (cluster.first_seen_at if cluster is not None else candidate.created_at).date()
    event = MarketEvent(
        event_date=event_date,
        title=candidate.title,
        summary=candidate.summary,
        event_type=candidate.event_type,
        region=candidate.region,
        asset_classes=candidate.asset_classes,
        impact_direction=candidate.impact_direction,
        regime_score=candidate.regime_score,
        confidence=candidate.confidence,
        status="confirmed",
        source_urls=_source_urls_for_candidate(s, candidate),
        notes=f"Confirmed from event candidate {candidate.id}",
    )
    s.add(event)
    candidate.status = "confirmed"
    return candidate, event


def _source_urls_for_candidate(s: Session, candidate: EventCandidate) -> list[str]:
    urls = []
    for article_id in candidate.evidence_article_ids:
        article = s.get(Article, article_id)
        if article is not None:
            urls.append(article.url)
    return urls
