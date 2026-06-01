from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.core.models import Base, Source


def test_session_scope_commits_and_rolls_back(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)

    with session_scope(engine) as s:
        s.add(Source(slug="a", name="A", adapter="rss"))
    with session_scope(engine) as s:
        assert s.query(Source).filter_by(slug="a").one().name == "A"

    import pytest
    with pytest.raises(RuntimeError), session_scope(engine) as s:
        s.add(Source(slug="b", name="B", adapter="rss"))
        raise RuntimeError("boom")
    with session_scope(engine) as s:
        assert s.query(Source).filter_by(slug="b").first() is None
