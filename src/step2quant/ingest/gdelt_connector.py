import json
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

from step2quant.fetching.client import FetchClient
from step2quant.ingest.models import RawItem

DEFAULT_GDELT_QUERY = (
    "(finance OR markets OR stocks OR inflation OR Fed OR SEC OR crypto OR Bitcoin)"
)
GDELT_DOC_API_URL = "https://api.gdeltproject.org/api/v2/doc/doc"


class GdeltIngestConnector:
    name = "gdelt"

    def __init__(self, fetcher: Any | None = None) -> None:
        self.fetcher = fetcher or FetchClient(min_delay=0, max_delay=0)

    def fetch(self, state: dict) -> list[RawItem]:
        source_slug = state.get("source_slug", "gdelt_market_news")
        body = self._fetch_body(self._build_url(state), state)
        payload = json.loads(body.decode("utf-8"))

        items: list[RawItem] = []
        for article in payload.get("articles", []):
            url = article.get("url") or ""
            title = article.get("title") or "(no title)"
            domain = article.get("domain")
            items.append(
                RawItem(
                    source_slug=source_slug,
                    external_id=url,
                    url=url,
                    title=title,
                    published_at=_parse_gdelt_timestamp(article.get("seendate")),
                    summary=article.get("socialimage"),
                    raw_meta={
                        "source_domain": domain,
                        "language": article.get("language"),
                        "country": article.get("sourcecountry"),
                    },
                )
            )
        return items

    def _build_url(self, state: dict) -> str:
        params = {
            "query": state.get("query", DEFAULT_GDELT_QUERY),
            "mode": "artlist",
            "format": "json",
            "maxrecords": str(state.get("max_records", 100)),
            "sort": state.get("sort", "hybridrel"),
        }
        if state.get("timespan"):
            params["timespan"] = state["timespan"]
        return f"{GDELT_DOC_API_URL}?{urlencode(params)}"

    def _fetch_body(self, url: str, state: dict) -> bytes:
        result = self.fetcher.get(url, state=state)
        if isinstance(result, tuple):
            _status, _headers, body = result
            return body
        if result.status == "not_modified":
            return b'{"articles":[]}'
        return result.body


def _parse_gdelt_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.strptime(value, "%Y%m%d%H%M%S").replace(tzinfo=UTC)
