from datetime import UTC, datetime

from step2quant.research.providers.web_search import (
    SearchResult,
    WebSearchEvidenceProvider,
    build_query_plan,
)


class FakeSearchClient:
    def __init__(self, results=None, error=None):
        self.results = results or []
        self.error = error
        self.queries = []

    def search(self, query, *, limit):
        self.queries.append((query, limit))
        if self.error:
            raise self.error
        return self.results


def test_query_plan_includes_subject_ticker_market_report_type_and_current_year():
    queries = build_query_plan(
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        report_type="company_deep_dive",
        now=datetime(2026, 6, 25, tzinfo=UTC),
    )

    first_query = queries[0]
    assert "Tencent" in first_query
    assert "0700" in first_query
    assert "HK" in first_query
    assert "company_deep_dive" in first_query
    assert "2026" in first_query


def test_search_results_become_evidence_candidates_with_retrieval_timestamp():
    client = FakeSearchClient(
        [
            SearchResult(
                title="Tencent annual results",
                url="https://example.com/tencent-results",
                snippet="Tencent reported revenue growth.",
            )
        ]
    )
    now = datetime(2026, 6, 25, tzinfo=UTC)
    provider = WebSearchEvidenceProvider(client=client, now=lambda: now)

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert len(evidence) == 1
    assert evidence[0].source_type == "news_search"
    assert evidence[0].title == "Tencent annual results"
    assert evidence[0].url == "https://example.com/tencent-results"
    assert evidence[0].claim == "Tencent reported revenue growth."
    assert evidence[0].retrieved_at == now


def test_empty_search_results_return_empty_evidence_without_error():
    provider = WebSearchEvidenceProvider(client=FakeSearchClient(results=[]))

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert evidence == []
    assert provider.warnings == []


def test_provider_timeout_is_captured_as_warning_not_crash():
    provider = WebSearchEvidenceProvider(client=FakeSearchClient(error=TimeoutError("slow")))

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert evidence == []
    assert provider.warnings == ["web_search timeout: slow"]
