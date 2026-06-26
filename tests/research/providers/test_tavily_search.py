from datetime import UTC, datetime

import httpx

from step2quant.research.providers.tavily_search import TavilySearchClient


def _client(handler) -> TavilySearchClient:
    return TavilySearchClient(
        api_key="tvly-test",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_search_maps_tavily_results_to_search_results():
    captured = {}

    def handler(request):
        import json

        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "title": "Tencent Q3 beat",
                        "url": "https://example.com/a",
                        "content": "腾讯三季度营收超预期。",
                        "published_date": "2026-05-01",
                        "score": 0.9,
                    }
                ]
            },
        )

    results = _client(handler).search("腾讯 0700 earnings", limit=3)

    assert captured["url"] == "https://api.tavily.com/search"
    assert captured["auth"] == "Bearer tvly-test"
    assert captured["body"]["query"] == "腾讯 0700 earnings"
    assert captured["body"]["max_results"] == 3
    assert len(results) == 1
    item = results[0]
    assert item.title == "Tencent Q3 beat"
    assert item.url == "https://example.com/a"
    assert item.snippet == "腾讯三季度营收超预期。"
    assert item.published_at == datetime(2026, 5, 1, tzinfo=UTC)


def test_search_tolerates_missing_optional_fields():
    def handler(request):
        return httpx.Response(
            200,
            json={"results": [{"title": "x", "url": "https://example.com/x", "content": "y"}]},
        )

    results = _client(handler).search("q", limit=5)

    assert len(results) == 1
    assert results[0].published_at is None


def test_search_empty_results_returns_empty_list():
    def handler(request):
        return httpx.Response(200, json={"results": []})

    assert _client(handler).search("q", limit=5) == []
