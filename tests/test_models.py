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
