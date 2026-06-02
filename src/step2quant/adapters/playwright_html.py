from __future__ import annotations

from collections.abc import Iterable

from .base import RawArticle, SourceState
from .html_list import HtmlListAdapter


class PlaywrightHtmlAdapter(HtmlListAdapter):
    """
    Same selector contract as HtmlListAdapter, but its presence signals to the
    collector to fetch via BrowserFetcher (Playwright) instead of httpx.
    """

    name = "playwright_html"

    def __init__(self, wait_for: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.wait_for = wait_for

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        raise NotImplementedError("collector injects HTTP body via parse()")
