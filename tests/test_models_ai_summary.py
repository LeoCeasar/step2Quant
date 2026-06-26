from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from step2quant.core.models import Article, Base, Source


def _engine(postgresql):
    url = (
        f"postgresql+psycopg://{postgresql.info.user}:@"
        f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    )
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    return eng


def test_article_persists_ai_summary(postgresql):
    eng = _engine(postgresql)
    with Session(eng) as s:
        src = Source(slug="s", name="S", adapter="rss")
        s.add(src)
        s.flush()
        a = Article(
            source_id=src.id, external_id="x", url="u", title="t",
            ai_summary="一句话摘要", ai_summary_at=datetime.now(UTC)
        )
        s.add(a)
        s.commit()
        article_id = a.id
    with Session(eng) as s2:
        got = s2.get(Article, article_id)
        assert got.ai_summary == "一句话摘要"
        assert got.ai_summary_at is not None
