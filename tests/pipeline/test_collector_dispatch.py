from unittest.mock import MagicMock

from step2quant.adapters.base import SourceState
from step2quant.adapters.html_list import HtmlListAdapter
from step2quant.adapters.playwright_html import PlaywrightHtmlAdapter
from step2quant.fetching.client import FetchResult
from step2quant.pipeline.collector import dispatch_fetch_for_source


def test_dispatch_uses_http_for_html_list():
    http = MagicMock()
    http.get.return_value = FetchResult(status="ok",
        body=b'<html><body><article class="post"><h2 class="entry-title"><a href="https://x/a">T</a></h2></article></body></html>')
    browser = MagicMock()
    adapter = HtmlListAdapter(
        url="https://x/",
        item_selector="article.post",
        title_selector="h2.entry-title a",
        link_selector="h2.entry-title a@href",
    )
    items = list(dispatch_fetch_for_source(http, browser, adapter, SourceState(),
                                            prefers_browser=False))
    assert items[0].title == "T"
    http.get.assert_called_once()
    browser.get.assert_not_called()


def test_dispatch_uses_browser_for_playwright_adapter():
    http = MagicMock()
    browser = MagicMock()
    browser.get.return_value = '<html><body><li class="t"><a href="https://x/a">P</a></li></body></html>'
    adapter = PlaywrightHtmlAdapter(
        url="https://x/", item_selector="li.t",
        title_selector="a", link_selector="a@href", wait_for="li.t",
    )
    items = list(dispatch_fetch_for_source(http, browser, adapter, SourceState(),
                                            prefers_browser=False))
    assert items[0].title == "P"
    browser.get.assert_called_once_with("https://x/", wait_for="li.t")


def test_dispatch_uses_browser_when_prefers_browser_true():
    http = MagicMock()
    browser = MagicMock()
    browser.get.return_value = '<html><body><article class="post"><h2 class="entry-title"><a href="https://x/a">T</a></h2></article></body></html>'
    adapter = HtmlListAdapter(
        url="https://x/", item_selector="article.post",
        title_selector="h2.entry-title a", link_selector="h2.entry-title a@href",
    )
    items = list(dispatch_fetch_for_source(http, browser, adapter, SourceState(),
                                            prefers_browser=True))
    assert items[0].title == "T"
    browser.get.assert_called_once()
    http.get.assert_not_called()


def test_dispatch_not_modified_yields_empty():
    http = MagicMock()
    http.get.return_value = FetchResult(status="not_modified")
    adapter = HtmlListAdapter(
        url="https://x/", item_selector="article.post",
        title_selector="a", link_selector="a@href",
    )
    items = list(dispatch_fetch_for_source(http, MagicMock(), adapter,
                                            SourceState(etag='"v1"'),
                                            prefers_browser=False))
    assert items == []
