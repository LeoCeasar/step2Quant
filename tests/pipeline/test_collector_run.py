from unittest.mock import MagicMock, patch

from step2quant.adapters.base import NeedsBrowser, RawArticle
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.core.models import Article, Base, Source
from step2quant.pipeline.collector import run_collector


def _engine(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    return engine, url


def test_run_skips_disabled_sources(postgresql):
    engine, _ = _engine(postgresql)
    with session_scope(engine) as s:
        s.add(Source(slug="on", name="On", adapter="rss", enabled=True))
        s.add(Source(slug="off", name="Off", adapter="rss", enabled=False))

    visited = []
    def fake_dispatch(http, browser, adapter, state, *, prefers_browser):
        visited.append("called")
        return []

    with patch("step2quant.pipeline.collector.dispatch_fetch_for_source",
               side_effect=fake_dispatch), \
         patch("step2quant.pipeline.collector.FetchClient"), \
         patch("step2quant.pipeline.collector.BrowserFetcher"), \
         patch("step2quant.pipeline.collector.build_adapter") as ba:
        ba.return_value = MagicMock(url="http://x/")
        run_collector(engine, sources_yaml=None)

    assert len(visited) == 1   # only the enabled one


def test_run_auto_upgrades_on_needs_browser(postgresql):
    engine, _ = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="cf", name="CF", adapter="html_list", enabled=True)
        s.add(src)
        s.flush()
        sid = src.id

    call_count = {"n": 0}
    def fake_dispatch(http, browser, adapter, state, *, prefers_browser):
        call_count["n"] += 1
        if call_count["n"] == 1 and not prefers_browser:
            raise NeedsBrowser()
        return [RawArticle(external_id="a", url="u", title="t")]

    with patch(
        "step2quant.pipeline.collector.dispatch_fetch_for_source",
        side_effect=fake_dispatch,
    ), patch("step2quant.pipeline.collector.FetchClient"), patch(
        "step2quant.pipeline.collector.BrowserFetcher"
    ), patch("step2quant.pipeline.collector.build_adapter") as ba:
        ba.return_value = MagicMock(url="https://cf/")
        run_collector(engine, sources_yaml=None)

    with session_scope(engine) as s:
        src = s.get(Source, sid)
        assert src.prefers_browser is True
        assert s.query(Article).count() == 1
