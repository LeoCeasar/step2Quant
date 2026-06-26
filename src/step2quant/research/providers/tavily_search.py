from __future__ import annotations

from datetime import UTC, datetime

import httpx

from step2quant.research.providers.web_search import SearchResult


def _parse_published(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        try:
            parsed = datetime.strptime(value.strip()[:10], "%Y-%m-%d")
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


class TavilySearchClient:
    """SearchClient backed by the Tavily Search REST API.

    Implements the ``SearchClient`` protocol consumed by
    ``WebSearchEvidenceProvider`` / ``OfficialFilingsProvider`` /
    ``InvestorRelationsProvider``.
    """

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.tavily.com",
        search_depth: str = "basic",
        topic: str = "general",
        timeout: float = 30.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.search_depth = search_depth
        self.topic = topic
        self._client = http_client or httpx.Client(timeout=timeout)

    def search(self, query: str, *, limit: int) -> list[SearchResult]:
        response = self._client.post(
            f"{self.base_url}/search",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "query": query,
                "max_results": limit,
                "search_depth": self.search_depth,
                "topic": self.topic,
                "include_answer": False,
            },
        )
        response.raise_for_status()
        data = response.json()
        results: list[SearchResult] = []
        for item in data.get("results", []):
            url = item.get("url")
            if not url:
                continue
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    url=url,
                    snippet=item.get("content", ""),
                    published_at=_parse_published(item.get("published_date")),
                )
            )
        return results
