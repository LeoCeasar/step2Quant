from datetime import UTC, datetime

from step2quant.core.models import (
    Article,
    ArticleAnalysis,
    NewsCluster,
    NewsClusterArticle,
    Source,
)
from step2quant.web import repository as repo


def _seed_signal_clusters(session):
    official = Source(slug="sec", name="SEC", adapter="rss")
    media = Source(slug="media", name="Market Media", adapter="rss")
    session.add_all([official, media])
    session.flush()

    high_articles = [
        Article(
            source_id=official.id if idx == 0 else media.id,
            external_id=f"high-{idx}",
            url=f"https://example.com/high-{idx}",
            title=f"High score article {idx}",
            published_at=datetime(2024, 1, 10, 10 + idx, tzinfo=UTC),
        )
        for idx in range(3)
    ]
    low_articles = [
        Article(
            source_id=media.id,
            external_id=f"low-{idx}",
            url=f"https://example.com/low-{idx}",
            title=f"Low score article {idx}",
            published_at=datetime(2024, 1, 9, 10 + idx, tzinfo=UTC),
        )
        for idx in range(2)
    ]
    session.add_all([*high_articles, *low_articles])
    session.flush()

    scores = [9, 6, 7, 3, 2]
    for article, score in zip([*high_articles, *low_articles], scores, strict=True):
        session.add(
            ArticleAnalysis(
                article_id=article.id,
                language="en",
                title_zh=f"{article.title} 中文",
                summary_zh=f"{article.title} 摘要",
                category="crypto_regulation",
                tickers=["BTC"],
                asset_classes=["crypto"],
                source_reliability_score=8 if article.source_id == official.id else 5,
                final_signal_score=score,
                reasoning_zh="监管事件影响资产定价。",
                regime_candidate=score >= 8,
            )
        )

    high_cluster = NewsCluster(
        cluster_key="high",
        title="High score article 0 中文",
        summary_zh="高分新闻簇摘要",
        category="crypto_regulation",
        asset_classes=["crypto"],
        tickers=["BTC"],
        representative_article_id=high_articles[0].id,
        final_signal_score=9,
        article_count=3,
        source_count=2,
        first_seen_at=high_articles[0].published_at,
        last_seen_at=high_articles[2].published_at,
    )
    high_cluster.articles = [
        NewsClusterArticle(
            article_id=article.id,
            similarity_score=90,
            is_representative=article.id == high_articles[0].id,
        )
        for article in high_articles
    ]

    low_cluster = NewsCluster(
        cluster_key="low",
        title="Low score article 0 中文",
        summary_zh="低分新闻簇摘要",
        category="crypto_regulation",
        asset_classes=["crypto"],
        tickers=["BTC"],
        representative_article_id=low_articles[0].id,
        final_signal_score=3,
        article_count=2,
        source_count=1,
        first_seen_at=low_articles[0].published_at,
        last_seen_at=low_articles[1].published_at,
    )
    low_cluster.articles = [
        NewsClusterArticle(
            article_id=article.id,
            similarity_score=88,
            is_representative=article.id == low_articles[0].id,
        )
        for article in low_articles
    ]

    session.add_all([high_cluster, low_cluster])
    session.commit()
    return high_cluster, low_cluster


def test_signal_cluster_repository_filters_and_returns_related_articles(session):
    high_cluster, _ = _seed_signal_clusters(session)

    clusters = repo.list_signal_clusters(
        session,
        min_score=7,
        category=None,
        asset_class=None,
        ticker=None,
        regime_candidate=None,
        limit=50,
        offset=0,
    )
    related = repo.list_cluster_related_articles(
        session, high_cluster.id, high_cluster.representative_article_id
    )

    assert [cluster.id for cluster in clusters] == [high_cluster.id]
    assert clusters[0].representative_article.title == "High score article 0"
    assert {article.title for article in related} == {
        "High score article 1",
        "High score article 2",
    }


def test_signal_cluster_repository_loads_article_analyses_in_batch(session):
    high_cluster, _ = _seed_signal_clusters(session)
    articles = [
        high_cluster.representative_article_id,
        *[
            article.id
            for article in repo.list_cluster_related_articles(
                session, high_cluster.id, high_cluster.representative_article_id
            )
        ],
    ]

    analyses = repo.get_article_analyses(session, articles)

    assert set(analyses) == set(articles)
    assert analyses[high_cluster.representative_article_id].regime_candidate is True


def test_signal_cluster_api_lists_representative_and_related_articles(client, session):
    high_cluster, _ = _seed_signal_clusters(session)

    response = client.get("/api/signals", params={"min_score": 7})

    assert response.status_code == 200, response.text
    rows = response.json()
    assert [row["id"] for row in rows] == [str(high_cluster.id)]
    assert rows[0]["representative_article"]["title"] == "High score article 0"
    assert {article["title"] for article in rows[0]["related_articles"]} == {
        "High score article 1",
        "High score article 2",
    }


def test_signal_cluster_api_filters_category_and_regime_candidate(client, session):
    high_cluster, _ = _seed_signal_clusters(session)

    rows = client.get(
        "/api/signals",
        params={"min_score": 8, "category": "crypto_regulation", "regime_candidate": "true"},
    ).json()

    assert [row["id"] for row in rows] == [str(high_cluster.id)]


def test_signal_cluster_detail_404(client):
    import uuid

    assert client.get(f"/api/signals/{uuid.uuid4()}").status_code == 404
