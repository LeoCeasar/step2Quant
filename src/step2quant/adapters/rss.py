from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime

import feedparser

from .base import RawArticle, SourceState


class RssAdapter:
    name = "rss"

    def __init__(self, url: str, **_):
        self.url = url

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        # Direct fetch path (used by health checks). For production runs, the
        # collector calls .parse(body) after fetching via FetchClient.
        parsed = feedparser.parse(self.url, etag=state.etag, modified=state.last_modified)
        return self._items_from_parsed(parsed)

    def parse(self, body: bytes) -> Iterable[RawArticle]:
        parsed = feedparser.parse(body)
        return self._items_from_parsed(parsed)

    def _items_from_parsed(self, parsed) -> list[RawArticle]:
        out: list[RawArticle] = []
        for entry in parsed.entries:
            link = entry.get("link") or entry.get("id") or ""
            external_id = entry.get("id") or entry.get("guid") or link
            published = None
            if entry.get("published_parsed"):
                published = datetime(*entry.published_parsed[:6], tzinfo=UTC)
            elif entry.get("updated_parsed"):
                published = datetime(*entry.updated_parsed[:6], tzinfo=UTC)

            raw_meta: dict = {}
            if entry.get("author"):
                raw_meta["author"] = entry.author
            tags = [t["term"] for t in entry.get("tags", []) if t.get("term")]
            if tags:
                raw_meta["categories"] = tags
            if entry.get("summary"):
                raw_meta["summary"] = entry.summary

            out.append(
                RawArticle(
                    external_id=str(external_id),
                    url=link,
                    title=entry.get("title", "(no title)"),
                    published_at=published,
                    raw_meta=raw_meta,
                )
            )
        return out
