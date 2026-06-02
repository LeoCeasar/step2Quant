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


def test_browser_retry_failure_is_isolated_per_source(postgresql):
    """If the NeedsBrowser retry itself throws (Playwright crash, AttributeError,
    parse error), the failure must be recorded on that source and the run loop
    must continue to the next source — not propagate and kill the whole run."""
    engine, _ = _engine(postgresql)
    with session_scope(engine) as s:
        s.add(Source(slug="cf_broken", name="CF Broken",
                     adapter="html_list", enabled=True))
        s.add(Source(slug="healthy", name="Healthy",
                     adapter="rss", enabled=True))

    visited = []
    def fake_dispatch(http, browser, adapter, state, *, prefers_browser):
        slug_url = getattr(adapter, "url", "")
        visited.append((slug_url, prefers_browser))
        if "broken" in slug_url and not prefers_browser:
            raise NeedsBrowser()
        if "broken" in slug_url and prefers_browser:
            raise AttributeError("'X' object has no attribute 'url'")
        return [RawArticle(external_id="ok", url="u", title="t")]

    def fake_build_adapter(name, **params):
        m = MagicMock()
        # Distinguish the two sources by URL
        m.url = "https://cf-broken/" if "broken" in str(params) else "https://healthy/"
        return m

    # Patch build_adapter to return distinct mocks per source slug
    call_n = {"n": 0}
    urls = ["https://cf-broken/", "https://healthy/"]
    def stateful_build_adapter(name, **params):
        m = MagicMock()
        m.url = urls[call_n["n"]]
        call_n["n"] += 1
        return m

    with patch(
        "step2quant.pipeline.collector.dispatch_fetch_for_source",
        side_effect=fake_dispatch,
    ), patch("step2quant.pipeline.collector.FetchClient"), patch(
        "step2quant.pipeline.collector.BrowserFetcher"
    ), patch("step2quant.pipeline.collector.build_adapter",
             side_effect=stateful_build_adapter):
        run_collector(engine, sources_yaml=None)

    with session_scope(engine) as s:
        broken = s.query(Source).filter_by(slug="cf_broken").one()
        healthy = s.query(Source).filter_by(slug="healthy").one()
        # Broken source: failure recorded; run continued
        assert broken.consecutive_failures == 1
        assert broken.last_error is not None and "AttributeError" in broken.last_error
        # Healthy source: succeeded, even though it came after the broken one
        assert healthy.consecutive_failures == 0
        assert s.query(Article).count() == 1
