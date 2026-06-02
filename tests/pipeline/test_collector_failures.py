from step2quant.adapters.base import RawArticle
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.core.models import Base, Source
from step2quant.pipeline.collector import AUTO_DISABLE_THRESHOLD, collect_one_source_safe


class GoodAdapter:
    name = "ok"

    def fetch(self, state):
        return [RawArticle("a", "http://x/a", "A")]


class BadAdapter:
    name = "boom"

    def fetch(self, state):
        raise RuntimeError("kaboom")


def _engine(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    return engine


def test_failed_source_increments_counter(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="x", name="X", adapter="boom")
        s.add(src)
        s.flush()
        sid = src.id
    collect_one_source_safe(engine, sid, BadAdapter())
    with session_scope(engine) as s:
        src = s.get(Source, sid)
        assert src.consecutive_failures == 1
        assert "kaboom" in (src.last_error or "")


def test_auto_disable_after_threshold(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(
            slug="x",
            name="X",
            adapter="boom",
            consecutive_failures=AUTO_DISABLE_THRESHOLD - 1,
        )
        s.add(src)
        s.flush()
        sid = src.id
    collect_one_source_safe(engine, sid, BadAdapter())
    with session_scope(engine) as s:
        src = s.get(Source, sid)
        assert src.consecutive_failures == AUTO_DISABLE_THRESHOLD
        assert src.enabled is False


def test_success_resets_counter(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(
            slug="x",
            name="X",
            adapter="ok",
            consecutive_failures=5,
            last_error="prev",
        )
        s.add(src)
        s.flush()
        sid = src.id
    collect_one_source_safe(engine, sid, GoodAdapter())
    with session_scope(engine) as s:
        src = s.get(Source, sid)
        assert src.consecutive_failures == 0
        assert src.last_error is None
