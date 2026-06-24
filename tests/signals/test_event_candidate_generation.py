from datetime import UTC, datetime

from sqlalchemy import select

from step2quant.core.models import (
    Article,
    ArticleAnalysis,
    EventCandidate,
    Source,
)
from step2quant.signals.aggregation import (
    auto_create_event_candidates,
    rebuild_clusters,
)


def _cluster_from_article(session, *, score, regime_candidate, external_id="a1"):
    source = Source(slug=f"src-{external_id}", name="Source", adapter="rss")
    session.add(source)
    session.flush()
    article = Article(
        source_id=source.id,
        external_id=external_id,
        url=f"https://example.com/{external_id}",
        title=f"Headline {external_id}",
        published_at=datetime(2024, 1, 10, 10, tzinfo=UTC),
    )
    session.add(article)
    session.flush()
    session.add(
        ArticleAnalysis(
            article_id=article.id,
            language="en",
            title_zh=f"标题 {external_id}",
            summary_zh="摘要",
            category="crypto_regulation",
            tickers=["BTC"],
            asset_classes=["crypto"],
            source_reliability_score=5,
            final_signal_score=score,
            regime_candidate=regime_candidate,
        )
    )
    session.flush()
    rebuild_clusters(session)
    session.flush()


def test_creates_candidate_for_high_score_cluster(session):
    _cluster_from_article(session, score=8, regime_candidate=False)

    created = auto_create_event_candidates(session, min_score=7)

    assert created == 1
    candidates = list(session.scalars(select(EventCandidate)))
    assert len(candidates) == 1
    assert candidates[0].status == "candidate"


def test_creates_candidate_for_regime_flagged_low_score_cluster(session):
    _cluster_from_article(session, score=3, regime_candidate=True)

    created = auto_create_event_candidates(session, min_score=7)

    assert created == 1


def test_skips_low_score_non_regime_cluster(session):
    _cluster_from_article(session, score=4, regime_candidate=False)

    created = auto_create_event_candidates(session, min_score=7)

    assert created == 0
    assert list(session.scalars(select(EventCandidate))) == []


def test_is_idempotent_and_does_not_duplicate(session):
    _cluster_from_article(session, score=9, regime_candidate=False)

    first = auto_create_event_candidates(session, min_score=7)
    second = auto_create_event_candidates(session, min_score=7)

    assert first == 1
    assert second == 0
    assert len(list(session.scalars(select(EventCandidate)))) == 1
