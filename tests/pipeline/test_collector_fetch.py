from datetime import UTC, datetime

from step2quant.adapters.base import RawArticle, SourceState
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.core.models import Article, Base, Source
from step2quant.pipeline.collector import collect_one_source


class FakeAdapter:
    name = "fake"

    def __init__(self, items):
        self._items = items

    def fetch(self, state: SourceState):
        return iter(self._items)


def _setup(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    with session_scope(engine) as s:
        src = Source(slug="x", name="X", adapter="fake", enabled=True)
        s.add(src)
        s.flush()
        src_id = src.id
    return engine, src_id


def test_collect_inserts_articles(postgresql):
    engine, src_id = _setup(postgresql)
    adapter = FakeAdapter([
        RawArticle(external_id="a", url="http://x/a", title="A",
                   published_at=datetime.now(UTC), raw_meta={}),
        RawArticle(external_id="b", url="http://x/b", title="B",
                   published_at=datetime.now(UTC), raw_meta={"k": "v"}),
    ])
    collect_one_source(engine, src_id, adapter)
    with session_scope(engine) as s:
        rows = s.query(Article).order_by(Article.title).all()
        assert [r.title for r in rows] == ["A", "B"]
        assert rows[1].raw_meta == {"k": "v"}


def test_collect_dedupes_repeated_runs(postgresql):
    engine, src_id = _setup(postgresql)
    item = RawArticle(external_id="a", url="http://x/a", title="A")
    collect_one_source(engine, src_id, FakeAdapter([item]))
    collect_one_source(engine, src_id, FakeAdapter([item, item]))   # same ext_id twice
    with session_scope(engine) as s:
        assert s.query(Article).count() == 1


def test_collect_updates_last_success_at(postgresql):
    engine, src_id = _setup(postgresql)
    collect_one_source(engine, src_id, FakeAdapter([
        RawArticle(external_id="a", url="http://x/a", title="A")
    ]))
    with session_scope(engine) as s:
        src = s.get(Source, src_id)
        assert src.last_run_at is not None
        assert src.last_success_at is not None
        assert src.consecutive_failures == 0
