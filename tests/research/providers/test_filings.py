from datetime import UTC, datetime

from step2quant.research.providers.filings import OfficialFilingsProvider
from step2quant.research.providers.web_search import SearchResult


class FakeSearchClient:
    def __init__(self, results):
        self.results = results
        self.queries = []

    def search(self, query, *, limit):
        self.queries.append((query, limit))
        return self.results


def test_sec_and_hkex_results_normalize_to_official_filing():
    provider = OfficialFilingsProvider(
        client=FakeSearchClient(
            [
                SearchResult(
                    title="Tencent annual report",
                    url="https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0320.pdf",
                    snippet="Annual report filed 2026-03-20.",
                ),
                SearchResult(
                    title="Apple 10-K",
                    url="https://www.sec.gov/Archives/edgar/data/320193/10-k.htm",
                    snippet="Form 10-K filed 2026-10-30.",
                ),
            ]
        )
    )

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert [item.source_type for item in evidence] == ["official_filing", "official_filing"]
    assert evidence[0].url.startswith("https://www1.hkexnews.hk")
    assert evidence[1].url.startswith("https://www.sec.gov")


def test_filing_date_is_parsed_and_duplicate_urls_are_deduped():
    provider = OfficialFilingsProvider(
        client=FakeSearchClient(
            [
                SearchResult(
                    title="Tencent annual report",
                    url="https://www1.hkexnews.hk/report.pdf",
                    snippet="Annual report filed 2026-03-20.",
                ),
                SearchResult(
                    title="Duplicate annual report",
                    url="https://www1.hkexnews.hk/report.pdf",
                    snippet="Same filing 2026-03-20.",
                ),
            ]
        )
    )

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert len(evidence) == 1
    assert evidence[0].published_at == datetime(2026, 3, 20, tzinfo=UTC)


def test_missing_filing_date_leaves_published_at_none_and_records_warning():
    provider = OfficialFilingsProvider(
        client=FakeSearchClient(
            [
                SearchResult(
                    title="Tencent filing without date",
                    url="https://www1.hkexnews.hk/no-date.pdf",
                    snippet="Annual report.",
                )
            ]
        )
    )

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert evidence[0].published_at is None
    assert provider.warnings == ["missing filing date: https://www1.hkexnews.hk/no-date.pdf"]
