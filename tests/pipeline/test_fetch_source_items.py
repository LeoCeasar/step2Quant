from unittest.mock import MagicMock, patch

from step2quant.adapters.base import NeedsBrowser, RawArticle, SourceState
from step2quant.pipeline.collector import fetch_source_items


def test_returns_http_items_without_browser_upgrade():
    adapter = MagicMock(url="https://x/")
    item = RawArticle(external_id="a", url="u", title="t")

    with patch(
        "step2quant.pipeline.collector.dispatch_fetch_for_source",
        return_value=[item],
    ) as dispatch:
        items = fetch_source_items(
            MagicMock(), MagicMock(), adapter, SourceState(), prefers_browser=False
        )

    assert items == [item]
    assert dispatch.call_count == 1


def test_upgrades_to_browser_on_needs_browser():
    adapter = MagicMock(url="https://x/")
    item = RawArticle(external_id="a", url="u", title="t")
    calls = []

    def fake_dispatch(http, browser, adapter, state, *, prefers_browser):
        calls.append(prefers_browser)
        if not prefers_browser:
            raise NeedsBrowser()
        return [item]

    with patch(
        "step2quant.pipeline.collector.dispatch_fetch_for_source",
        side_effect=fake_dispatch,
    ):
        items = fetch_source_items(
            MagicMock(), MagicMock(), adapter, SourceState(), prefers_browser=False
        )

    assert items == [item]
    assert calls == [False, True]
