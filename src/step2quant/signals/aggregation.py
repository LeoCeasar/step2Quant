"""Article clustering service for signal aggregation."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from step2quant.core.models import (
    Article,
    ArticleAnalysis,
    EventCandidate,
    NewsCluster,
    NewsClusterArticle,
)
from step2quant.signals.similarity import cluster_candidate_key, token_similarity

MATCH_WINDOW = timedelta(hours=48)
MIN_TITLE_SIMILARITY = 70
# A cluster is promoted to an event candidate (for human review) when it is
# regime-flagged OR scores at/above this threshold. Tune to trade queue volume
# against signal quality.
MIN_CANDIDATE_SCORE = 7


def assign_article_to_cluster(s: Session, article_id: UUID) -> NewsCluster:
    article = s.get(Article, article_id)
    if article is None:
        raise ValueError(f"article not found: {article_id}")
    analysis = _analysis_for_article(s, article.id)
    if analysis is None:
        raise ValueError(f"article analysis not found: {article_id}")

    cluster = _find_matching_cluster(s, article, analysis)
    if cluster is None:
        seen_at = article.published_at or article.fetched_at
        cluster = NewsCluster(
            cluster_key=cluster_candidate_key(
                _analysis_title(article, analysis),
                article.published_at,
                analysis.category,
                analysis.tickers,
            ),
            title=analysis.title_zh or article.title,
            summary_zh=analysis.summary_zh,
            category=analysis.category,
            asset_classes=analysis.asset_classes,
            tickers=[ticker.upper() for ticker in analysis.tickers],
            representative_article_id=article.id,
            final_signal_score=analysis.final_signal_score,
            article_count=0,
            source_count=0,
            first_seen_at=seen_at,
            last_seen_at=seen_at,
        )
        s.add(cluster)
        s.flush()

    _upsert_membership(s, cluster, article, analysis)
    refresh_cluster_representative(s, cluster.id)
    return cluster


def refresh_cluster_representative(s: Session, cluster_id: UUID) -> None:
    cluster = s.get(NewsCluster, cluster_id)
    if cluster is None:
        raise ValueError(f"cluster not found: {cluster_id}")

    rows = list(
        s.execute(
            select(Article, ArticleAnalysis)
            .join(NewsClusterArticle, NewsClusterArticle.article_id == Article.id)
            .join(ArticleAnalysis, ArticleAnalysis.article_id == Article.id)
            .where(NewsClusterArticle.cluster_id == cluster_id)
            .order_by(
                ArticleAnalysis.final_signal_score.desc(),
                ArticleAnalysis.source_reliability_score.desc(),
                Article.published_at.desc().nullslast(),
                Article.fetched_at.desc(),
            )
        )
    )
    if not rows:
        return

    representative_article, representative_analysis = rows[0]
    article_ids = [article.id for article, _analysis in rows]
    source_count = s.scalar(
        select(func.count(func.distinct(Article.source_id))).where(Article.id.in_(article_ids))
    )
    seen_values = [article.published_at or article.fetched_at for article, _analysis in rows]

    cluster.representative_article_id = representative_article.id
    cluster.title = representative_analysis.title_zh or representative_article.title
    cluster.summary_zh = representative_analysis.summary_zh
    cluster.category = representative_analysis.category
    cluster.asset_classes = representative_analysis.asset_classes
    cluster.tickers = [ticker.upper() for ticker in representative_analysis.tickers]
    cluster.final_signal_score = representative_analysis.final_signal_score
    cluster.article_count = len(rows)
    cluster.source_count = int(source_count or 0)
    cluster.first_seen_at = min(seen_values)
    cluster.last_seen_at = max(seen_values)

    s.execute(
        delete(NewsClusterArticle).where(
            NewsClusterArticle.cluster_id == cluster_id,
            NewsClusterArticle.article_id.not_in(article_ids),
        )
    )
    for article, _analysis in rows:
        membership = s.get(
            NewsClusterArticle,
            {"cluster_id": cluster_id, "article_id": article.id},
        )
        if membership is not None:
            membership.is_representative = article.id == representative_article.id


def rebuild_clusters(s: Session, since: datetime | None = None) -> int:
    stmt = (
        select(Article.id)
        .join(ArticleAnalysis, ArticleAnalysis.article_id == Article.id)
        .order_by(Article.published_at.asc().nullslast(), Article.fetched_at.asc())
    )
    if since is not None:
        stmt = stmt.where(Article.fetched_at >= since)
    created_before = set(s.scalars(select(NewsCluster.id)))
    for article_id in s.scalars(stmt):
        assign_article_to_cluster(s, article_id)
    created_after = set(s.scalars(select(NewsCluster.id)))
    return len(created_after - created_before)


def _find_matching_cluster(
    s: Session, article: Article, analysis: ArticleAnalysis
) -> NewsCluster | None:
    published_at = article.published_at or article.fetched_at
    window_start = published_at - MATCH_WINDOW
    window_end = published_at + MATCH_WINDOW
    stmt = select(NewsCluster).where(
        NewsCluster.category == analysis.category,
        NewsCluster.last_seen_at >= window_start,
        NewsCluster.first_seen_at <= window_end,
    )
    candidates = list(s.scalars(stmt))
    article_title = _analysis_title(article, analysis)
    article_tickers = {ticker.upper() for ticker in analysis.tickers}
    article_assets = set(analysis.asset_classes)
    best: tuple[int, NewsCluster] | None = None
    for cluster in candidates:
        if not _overlaps(article_tickers, set(cluster.tickers)) and not _overlaps(
            article_assets, set(cluster.asset_classes)
        ):
            continue
        similarity = token_similarity(article_title, cluster.title)
        if cluster.representative_article is not None:
            similarity = max(
                similarity,
                token_similarity(article.title, cluster.representative_article.title),
            )
        if similarity < MIN_TITLE_SIMILARITY:
            continue
        if best is None or similarity > best[0]:
            best = (similarity, cluster)
    return best[1] if best is not None else None


def _upsert_membership(
    s: Session,
    cluster: NewsCluster,
    article: Article,
    analysis: ArticleAnalysis,
) -> None:
    membership = s.get(
        NewsClusterArticle,
        {"cluster_id": cluster.id, "article_id": article.id},
    )
    similarity = token_similarity(_analysis_title(article, analysis), cluster.title)
    if membership is None:
        s.add(
            NewsClusterArticle(
                cluster_id=cluster.id,
                article_id=article.id,
                similarity_score=similarity,
            )
        )
    else:
        membership.similarity_score = similarity
    s.flush()


def _analysis_for_article(s: Session, article_id: UUID) -> ArticleAnalysis | None:
    return s.scalars(
        select(ArticleAnalysis).where(ArticleAnalysis.article_id == article_id)
    ).first()


def _analysis_title(article: Article, analysis: ArticleAnalysis) -> str:
    return analysis.title_zh or article.title


def _overlaps(left: set, right: set) -> bool:
    return bool(left and right and left.intersection(right))


def auto_create_event_candidates(s: Session, *, min_score: int = MIN_CANDIDATE_SCORE) -> int:
    """Promote qualifying signal clusters to event candidates for human review.

    Trigger: the cluster is regime-flagged (per its representative article's
    analysis) OR its ``final_signal_score`` is at/above ``min_score``. Created
    rows have ``status='candidate'`` and still require human confirm/dismiss, so
    this only feeds the review queue — it does not confirm anything. Idempotent:
    clusters that already have a candidate/confirmed row are skipped.
    """
    stmt = (
        select(NewsCluster)
        .outerjoin(
            ArticleAnalysis,
            ArticleAnalysis.article_id == NewsCluster.representative_article_id,
        )
        .where(
            or_(
                NewsCluster.final_signal_score >= min_score,
                ArticleAnalysis.regime_candidate.is_(True),
            )
        )
    )
    created = 0
    for cluster in s.scalars(stmt):
        already = s.scalars(
            select(EventCandidate.id)
            .where(
                EventCandidate.cluster_id == cluster.id,
                EventCandidate.status.in_(["candidate", "confirmed"]),
            )
            .limit(1)
        ).first()
        if already is not None:
            continue
        evidence = [
            str(article_id)
            for article_id in s.scalars(
                select(NewsClusterArticle.article_id).where(
                    NewsClusterArticle.cluster_id == cluster.id
                )
            )
        ]
        s.add(
            EventCandidate(
                cluster_id=cluster.id,
                title=cluster.title,
                summary=cluster.summary_zh or cluster.title,
                event_type=cluster.category,
                asset_classes=cluster.asset_classes,
                impact_direction="unknown",
                regime_score=min(max(round(cluster.final_signal_score / 2), 0), 5),
                confidence="high" if cluster.final_signal_score >= 8 else "medium",
                evidence_article_ids=evidence,
                status="candidate",
            )
        )
        created += 1
    return created
