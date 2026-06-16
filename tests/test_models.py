import uuid
from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from step2quant.core.models import Article, Base, Source


def test_create_and_persist_models(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        src = Source(slug="ssrn", name="SSRN", adapter="ssrn", enabled=True)
        s.add(src)
        s.commit()
        art = Article(
            source_id=src.id,
            external_id="abc-123",
            url="https://example.com/a",
            title="Test paper",
            published_at=datetime.now(UTC),
            raw_meta={"author": "Doe"},
        )
        s.add(art)
        s.commit()
        assert isinstance(art.id, uuid.UUID)
        assert art.digest_sent_at is None
        assert art.ai_processed_at is None
        assert art.raw_meta == {"author": "Doe"}


def test_unique_constraint_on_source_external_id(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    import pytest
    from sqlalchemy.exc import IntegrityError
    with Session(engine) as s:
        src = Source(slug="a", name="A", adapter="rss")
        s.add(src)
        s.commit()
        s.add(Article(source_id=src.id, external_id="x", url="u1", title="t1"))
        s.commit()
        s.add(Article(source_id=src.id, external_id="x", url="u2", title="t2"))
        with pytest.raises(IntegrityError):
            s.commit()


def test_knowledge_hierarchy_persists(postgresql):
    from step2quant.core.models import (
        Article,
        CardArticleLink,
        KnowledgeCard,
        KnowledgeDomain,
        KnowledgeTopic,
        Source,
    )
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        dom = KnowledgeDomain(slug="basics", name="基础知识")
        s.add(dom)
        s.flush()
        topic = KnowledgeTopic(domain_id=dom.id, slug="greeks", name="期权希腊字母")
        s.add(topic)
        s.flush()
        card = KnowledgeCard(
            topic_id=topic.id,
            slug="delta",
            title="Delta",
            body_md="# Delta\nrate of change",
        )
        s.add(card)
        s.commit()
        assert card.card_type == "basic"
        assert card.structured == {}
        assert card.strategy_id is None
        assert card.created_at is not None
        src = Source(slug="src1", name="Src", adapter="rss")
        s.add(src)
        s.flush()
        art = Article(source_id=src.id, external_id="e1", url="http://u", title="Paper")
        s.add(art)
        s.flush()
        s.add(CardArticleLink(card_id=card.id, article_id=art.id, note="source"))
        s.commit()
        link = s.get(CardArticleLink, {"card_id": card.id, "article_id": art.id})
        assert link is not None
        assert link.note == "source"


def test_card_topic_slug_unique(postgresql):
    import pytest
    from sqlalchemy.exc import IntegrityError

    from step2quant.core.models import KnowledgeCard, KnowledgeDomain, KnowledgeTopic
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        dom = KnowledgeDomain(slug="d", name="D")
        s.add(dom)
        s.flush()
        topic = KnowledgeTopic(domain_id=dom.id, slug="t", name="T")
        s.add(topic)
        s.flush()
        s.add(KnowledgeCard(topic_id=topic.id, slug="x", title="A", body_md="a"))
        s.commit()
        s.add(KnowledgeCard(topic_id=topic.id, slug="x", title="B", body_md="b"))
        with pytest.raises(IntegrityError):
            s.commit()


def test_market_event_assets_persist(postgresql):
    from datetime import date

    from step2quant.core.models import EventAsset, MarketEvent

    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        event = MarketEvent(
            event_date=date(2024, 1, 10),
            end_date=date(2024, 1, 12),
            title="ETF approved",
            summary="A structural catalyst.",
            asset_classes=["crypto", "us_equity"],
            source_urls=["https://www.sec.gov/"],
        )
        event.assets = [
            EventAsset(symbol="BTC", market="CRYPTO", asset_name="Bitcoin"),
            EventAsset(symbol="COIN", market="US", asset_name="Coinbase"),
        ]
        s.add(event)
        s.commit()

        assert event.id is not None
        assert event.event_date == date(2024, 1, 10)
        assert [asset.symbol for asset in event.assets] == ["BTC", "COIN"]


def test_signal_cluster_tracks_representative_and_related_articles(postgresql):
    from sqlalchemy import select

    from step2quant.core.models import ArticleAnalysis, NewsCluster, NewsClusterArticle

    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        src = Source(slug="signals", name="Signal Source", adapter="rss")
        s.add(src)
        s.flush()
        articles = [
            Article(
                source_id=src.id,
                external_id=f"sig-{idx}",
                url=f"https://example.com/sig-{idx}",
                title=f"Bitcoin ETF approval update {idx}",
                published_at=datetime(2024, 1, 10, 8 + idx, tzinfo=UTC),
            )
            for idx in range(3)
        ]
        s.add_all(articles)
        s.flush()
        for idx, article in enumerate(articles):
            s.add(
                ArticleAnalysis(
                    article_id=article.id,
                    language="en",
                    title_zh=f"比特币 ETF 批准更新 {idx}",
                    category="crypto_regulation",
                    tickers=["BTC"],
                    asset_classes=["crypto"],
                    source_reliability_score=7 + idx,
                    final_signal_score=6 + idx,
                )
            )
        cluster = NewsCluster(
            cluster_key="crypto_regulation:btc:2024-01-10",
            title="比特币 ETF 批准更新 2",
            summary_zh="多家媒体报道同一 ETF 批准事件。",
            category="crypto_regulation",
            tickers=["BTC"],
            asset_classes=["crypto"],
            representative_article_id=articles[2].id,
            final_signal_score=8,
            article_count=3,
            source_count=1,
            first_seen_at=articles[0].published_at,
            last_seen_at=articles[2].published_at,
        )
        cluster.articles = [
            NewsClusterArticle(
                article_id=article.id,
                similarity_score=95,
                is_representative=article.id == articles[2].id,
            )
            for article in articles
        ]
        s.add(cluster)
        s.commit()

        representative_links = list(
            s.scalars(
                select(NewsClusterArticle).where(
                    NewsClusterArticle.cluster_id == cluster.id,
                    NewsClusterArticle.is_representative.is_(True),
                )
            )
        )
        related_links = list(
            s.scalars(
                select(NewsClusterArticle).where(
                    NewsClusterArticle.cluster_id == cluster.id,
                    NewsClusterArticle.is_representative.is_(False),
                )
            )
        )
        assert [link.article_id for link in representative_links] == [articles[2].id]
        assert {link.article_id for link in related_links} == {articles[0].id, articles[1].id}

        s.delete(cluster)
        s.commit()

        remaining_links = list(
            s.scalars(
                select(NewsClusterArticle).where(NewsClusterArticle.cluster_id == cluster.id)
            )
        )
        assert remaining_links == []


def test_article_asset_links_persist(postgresql):
    from sqlalchemy import select

    from step2quant.core.models import ArticleAssetLink

    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        src = Source(slug="asset-source", name="Asset Source", adapter="rss")
        s.add(src)
        s.flush()
        article = Article(
            source_id=src.id,
            external_id="asset-link-1",
            url="https://example.com/asset-link-1",
            title="SEC approves spot Bitcoin ETF",
            published_at=datetime.now(UTC),
        )
        s.add(article)
        s.flush()

        link = ArticleAssetLink(
            article_id=article.id,
            symbol="BTC",
            market="CRYPTO",
            asset_class="crypto",
            relationship="underlying",
            direction_hint="bullish",
            confidence=0.9,
        )
        s.add(link)
        s.commit()

        loaded = s.scalar(select(ArticleAssetLink).where(ArticleAssetLink.article_id == article.id))
        assert loaded is not None
        assert loaded.symbol == "BTC"
        assert loaded.market == "CRYPTO"
        assert loaded.confidence == 0.9
