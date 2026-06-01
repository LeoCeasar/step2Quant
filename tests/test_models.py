import uuid
from datetime import datetime, UTC
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from step2quant.core.models import Base, Article, Source, DigestRun, Strategy, Backtest, Report


def test_create_and_persist_models(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        src = Source(slug="ssrn", name="SSRN", adapter="ssrn", enabled=True)
        s.add(src); s.commit()
        art = Article(
            source_id=src.id,
            external_id="abc-123",
            url="https://example.com/a",
            title="Test paper",
            published_at=datetime.now(UTC),
            raw_meta={"author": "Doe"},
        )
        s.add(art); s.commit()
        assert isinstance(art.id, uuid.UUID)
        assert art.digest_sent_at is None
        assert art.ai_processed_at is None
        assert art.raw_meta == {"author": "Doe"}


def test_unique_constraint_on_source_external_id(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    from sqlalchemy.exc import IntegrityError
    import pytest
    with Session(engine) as s:
        src = Source(slug="a", name="A", adapter="rss")
        s.add(src); s.commit()
        s.add(Article(source_id=src.id, external_id="x", url="u1", title="t1"))
        s.commit()
        s.add(Article(source_id=src.id, external_id="x", url="u2", title="t2"))
        with pytest.raises(IntegrityError):
            s.commit()
