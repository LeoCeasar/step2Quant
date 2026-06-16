from datetime import UTC, datetime

from sqlalchemy import select

from step2quant.core.models import Article, ArticleAnalysis, NewsClusterArticle, Source
from step2quant.signals.aggregation import assign_article_to_cluster, rebuild_clusters


def _add_article(
    session,
    source,
    *,
    external_id,
    title,
    title_zh,
    score,
    reliability,
    published_at,
    ticker="BTC",
):
    article = Article(
        source_id=source.id,
        external_id=external_id,
        url=f"https://example.com/{external_id}",
        title=title,
        published_at=published_at,
    )
    session.add(article)
    session.flush()
    session.add(
        ArticleAnalysis(
            article_id=article.id,
            language="en",
            title_zh=title_zh,
            summary_zh=f"{title_zh} 摘要",
            category="crypto_regulation",
            tickers=[ticker],
            asset_classes=["crypto"],
            source_reliability_score=reliability,
            final_signal_score=score,
        )
    )
    session.flush()
    return article


def test_assigns_similar_articles_to_one_cluster_and_selects_highest_score(session):
    official = Source(slug="sec", name="SEC", adapter="rss")
    media = Source(slug="media", name="Media", adapter="rss")
    session.add_all([official, media])
    session.flush()
    a1 = _add_article(
        session,
        official,
        external_id="a1",
        title="SEC approves Bitcoin ETF",
        title_zh="SEC 批准比特币 ETF",
        score=8,
        reliability=9,
        published_at=datetime(2024, 1, 10, 10, tzinfo=UTC),
    )
    a2 = _add_article(
        session,
        media,
        external_id="a2",
        title="SEC approves Bitcoin ETF!",
        title_zh="比特币 ETF 获批",
        score=6,
        reliability=5,
        published_at=datetime(2024, 1, 10, 11, tzinfo=UTC),
    )
    a3 = _add_article(
        session,
        media,
        external_id="a3",
        title="Bitcoin ETF approval by SEC",
        title_zh="SEC 批准现货比特币 ETF",
        score=7,
        reliability=5,
        published_at=datetime(2024, 1, 10, 12, tzinfo=UTC),
    )

    clusters_created = rebuild_clusters(session)
    session.commit()

    assert clusters_created == 1
    cluster = assign_article_to_cluster(session, a1.id)
    assert cluster.representative_article_id == a1.id
    assert cluster.title == "SEC 批准比特币 ETF"
    assert cluster.article_count == 3
    assert cluster.source_count == 2
    links = list(
        session.scalars(
            select(NewsClusterArticle).where(NewsClusterArticle.cluster_id == cluster.id)
        )
    )
    assert {link.article_id for link in links} == {a1.id, a2.id, a3.id}
    assert [link.article_id for link in links if link.is_representative] == [a1.id]


def test_better_later_article_replaces_representative(session):
    source = Source(slug="src", name="Source", adapter="rss")
    session.add(source)
    session.flush()
    first = _add_article(
        session,
        source,
        external_id="first",
        title="SEC approves Bitcoin ETF",
        title_zh="旧标题",
        score=6,
        reliability=5,
        published_at=datetime(2024, 1, 10, 10, tzinfo=UTC),
    )
    better = _add_article(
        session,
        source,
        external_id="better",
        title="SEC approves Bitcoin ETF",
        title_zh="高分标题",
        score=9,
        reliability=8,
        published_at=datetime(2024, 1, 10, 11, tzinfo=UTC),
    )

    assign_article_to_cluster(session, first.id)
    cluster = assign_article_to_cluster(session, better.id)

    assert cluster.representative_article_id == better.id
    assert cluster.title == "高分标题"
    assert cluster.final_signal_score == 9
