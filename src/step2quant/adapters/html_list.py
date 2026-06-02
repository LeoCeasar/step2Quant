from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import RawArticle, SourceState


class HtmlListAdapter:
    """
    Generic list-page adapter. Selectors support an optional '@attr' suffix to
    extract an attribute instead of text. Example: 'a@href'.
    """

    name = "html_list"

    def __init__(
        self,
        url: str,
        item_selector: str,
        title_selector: str,
        link_selector: str,
        date_selector: str | None = None,
        **_,
    ):
        self.url = url
        self.item_selector = item_selector
        self.title_selector = title_selector
        self.link_selector = link_selector
        self.date_selector = date_selector

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        raise NotImplementedError("collector injects HTTP body via parse()")

    def parse(self, body: bytes) -> Iterable[RawArticle]:
        soup = BeautifulSoup(body, "lxml")
        out: list[RawArticle] = []
        for el in soup.select(self.item_selector):
            title = self._extract(el, self.title_selector)
            link = self._extract(el, self.link_selector)
            if not (title and link):
                continue
            link = urljoin(self.url, link)
            published = None
            if self.date_selector:
                dt_raw = self._extract(el, self.date_selector)
                if dt_raw:
                    published = self._parse_dt(dt_raw)
            out.append(
                RawArticle(
                    external_id=link,
                    url=link,
                    title=title.strip(),
                    published_at=published,
                    raw_meta={},
                )
            )
        return out

    @staticmethod
    def _extract(el, selector: str) -> str | None:
        sel, _, attr = selector.partition("@")
        target = el.select_one(sel) if sel else el
        if target is None:
            return None
        return target.get(attr) if attr else target.get_text(strip=True)

    @staticmethod
    def _parse_dt(s: str) -> datetime | None:
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
