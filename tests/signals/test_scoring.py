from datetime import UTC, datetime, timedelta

from step2quant.core.models import Article, ArticleAnalysis, Source
from step2quant.signals.scoring import (
    final_signal_score,
    score_article_heuristic,
    score_pending_articles,
)


def _article(title, published_at=None):
    source = Source(slug="sec", name="SEC", adapter="rss")
    return Article(
        source_id=source.id,
        external_id="x",
        url="https://example.com/x",
        title=title,
        published_at=published_at or datetime.now(UTC),
    )


def test_official_source_receives_higher_reliability_score():
    article = _article("SEC approves Bitcoin ETF")
    official = Source(slug="sec", name="SEC", adapter="rss")
    social = Source(slug="reddit", name="Reddit", adapter="rss")

    assert score_article_heuristic(article, official).source_reliability_score > (
        score_article_heuristic(article, social).source_reliability_score
    )


def test_market_sensitive_keywords_raise_sensitivity():
    source = Source(slug="market", name="Market", adapter="rss")
    sensitive = _article("SEC lawsuit and ETF approval changes crypto regulation")
    routine = _article("Weekly market commentary")

    assert score_article_heuristic(sensitive, source).market_sensitivity_score > (
        score_article_heuristic(routine, source).market_sensitivity_score
    )


def test_recent_articles_score_higher_than_stale_articles():
    source = Source(slug="market", name="Market", adapter="rss")
    recent = _article("Fed rate decision", datetime.now(UTC) - timedelta(hours=2))
    stale = _article("Fed rate decision", datetime.now(UTC) - timedelta(days=10))

    assert score_article_heuristic(recent, source).timeliness_score > (
        score_article_heuristic(stale, source).timeliness_score
    )


def test_related_count_increases_confirmation_score():
    source = Source(slug="market", name="Market", adapter="rss")
    article = _article("SEC approves Bitcoin ETF")

    assert score_article_heuristic(
        article, source, related_count=3
    ).cross_source_confirmation_score > (
        score_article_heuristic(article, source, related_count=0).cross_source_confirmation_score
    )


def test_final_score_is_clamped_between_zero_and_ten():
    source = Source(slug="sec", name="SEC", adapter="rss")
    score = final_signal_score(
        score_article_heuristic(_article("approval ban lawsuit ETF"), source)
    )

    assert 0 <= score <= 10


def test_score_pending_stores_heuristic_without_creating_ai_analysis(session):
    source = Source(slug="sec", name="SEC", adapter="rss")
    session.add(source)
    session.flush()
    article = Article(
        source_id=source.id,
        external_id="scored",
        url="https://example.com/scored",
        title="SEC approves Bitcoin ETF",
    )
    session.add(article)
    session.flush()

    count = score_pending_articles(session, limit=10)
    session.flush()

    assert count == 1
    assert "heuristic_signal" in article.raw_meta
    assert article.raw_meta["heuristic_signal"]["final_signal_score"] >= 0
    assert session.query(ArticleAnalysis).filter_by(article_id=article.id).count() == 0
