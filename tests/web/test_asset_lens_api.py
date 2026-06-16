from datetime import UTC, date, datetime

from step2quant.core.models import (
    Article,
    ArticleAnalysis,
    ArticleAssetLink,
    EventAsset,
    MarketEvent,
    NewsCluster,
    NewsClusterArticle,
    Source,
)


def test_asset_lens_api_returns_signals_and_events(client, session):
    source = Source(slug="sec-asset", name="SEC", adapter="rss")
    session.add(source)
    session.flush()
    article = Article(
        source_id=source.id,
        external_id="asset-btc",
        url="https://example.com/btc",
        title="SEC approves spot Bitcoin ETF",
        published_at=datetime(2024, 1, 10, 10, tzinfo=UTC),
    )
    session.add(article)
    session.flush()
    session.add(
        ArticleAnalysis(
            article_id=article.id,
            title_zh="SEC 批准比特币 ETF",
            summary_zh="监管批准改变机构入场通道。",
            category="crypto_regulation",
            tickers=["BTC"],
            asset_classes=["crypto"],
            final_signal_score=9,
            regime_candidate=True,
        )
    )
    session.add(
        ArticleAssetLink(
            article_id=article.id,
            symbol="BTC",
            market="CRYPTO",
            asset_class="crypto",
            relationship="underlying",
            confidence=0.9,
        )
    )
    cluster = NewsCluster(
        cluster_key="asset-btc-cluster",
        title="SEC 批准比特币 ETF",
        summary_zh="监管批准改变机构入场通道。",
        category="crypto_regulation",
        asset_classes=["crypto"],
        tickers=["BTC"],
        representative_article_id=article.id,
        final_signal_score=9,
        article_count=1,
        source_count=1,
        first_seen_at=article.published_at,
        last_seen_at=article.published_at,
    )
    cluster.articles = [
        NewsClusterArticle(article_id=article.id, similarity_score=100, is_representative=True)
    ]
    event = MarketEvent(
        event_date=date(2024, 1, 10),
        title="Bitcoin spot ETF approved",
        summary="Institutional access channel changed.",
        event_type="regulation",
        asset_classes=["crypto"],
        regime_score=5,
        status="confirmed",
        source_urls=["https://www.sec.gov/"],
    )
    event.assets = [
        EventAsset(symbol="BTC", market="CRYPTO", asset_name="Bitcoin", asset_class="crypto")
    ]
    session.add_all([cluster, event])
    session.commit()

    response = client.get("/api/assets/BTC")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["symbol"] == "BTC"
    assert len(payload["signals"]) == 1
    assert len(payload["events"]) == 1
    assert payload["signals"][0]["title"] == "SEC 批准比特币 ETF"
    assert payload["events"][0]["title"] == "Bitcoin spot ETF approved"
