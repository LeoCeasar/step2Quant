from datetime import UTC, datetime
from typing import Any

import feedparser

from step2quant.fetching.client import FetchClient
from step2quant.ingest.models import RawItem


class RssIngestConnector:
    name = "rss"

    def __init__(self, fetcher: Any | None = None) -> None:
        self.fetcher = fetcher or FetchClient(min_delay=0, max_delay=0)

    def fetch(self, state: dict) -> list[RawItem]:
        source_slug = state["source_slug"]
        url = state["url"]
        body = self._fetch_body(url, state)
        parsed = feedparser.parse(body)

        items: list[RawItem] = []
        for entry in parsed.entries:
            link = entry.get("link") or entry.get("id") or ""
            external_id = str(entry.get("id") or entry.get("guid") or link)
            raw_meta: dict[str, Any] = {}

            if entry.get("author"):
                raw_meta["author"] = entry.author
            tags = [tag["term"] for tag in entry.get("tags", []) if tag.get("term")]
            if tags:
                raw_meta["categories"] = tags

            items.append(
                RawItem(
                    source_slug=source_slug,
                    external_id=external_id,
                    url=link,
                    title=entry.get("title", "(no title)"),
                    published_at=self._published_at(entry),
                    summary=entry.get("summary"),
                    raw_meta=raw_meta,
                )
            )
        return items

    def _fetch_body(self, url: str, state: dict) -> bytes:
        result = self.fetcher.get(url, state=state)
        if isinstance(result, tuple):
            _status, _headers, body = result
            return body
        if result.status == "not_modified":
            return b""
        return result.body

    def _published_at(self, entry) -> datetime | None:
        if entry.get("published_parsed"):
            return datetime(*entry.published_parsed[:6], tzinfo=UTC)
        if entry.get("updated_parsed"):
            return datetime(*entry.updated_parsed[:6], tzinfo=UTC)
        return None
