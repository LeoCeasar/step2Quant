from datetime import UTC, datetime

from step2quant.research.providers.investor_relations import InvestorRelationsProvider
from step2quant.research.providers.web_search import SearchResult


class FakeSearchClient:
    def __init__(self, results):
        self.results = results

    def search(self, query, *, limit):
        return self.results


def test_ir_result_normalizes_to_investor_relations():
    provider = InvestorRelationsProvider(
        client=FakeSearchClient(
            [
                SearchResult(
                    title="Tencent quarterly results presentation",
                    url="https://www.tencent.com/en-us/investors/results/2026q1.pdf",
                    snippet="Investor presentation released 2026-05-14.",
                )
            ]
        )
    )

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert len(evidence) == 1
    assert evidence[0].source_type == "investor_relations"
    assert evidence[0].title == "Tencent quarterly results presentation"
    assert evidence[0].claim == "Investor presentation released 2026-05-14."


def test_ir_release_date_is_parsed_when_present():
    provider = InvestorRelationsProvider(
        client=FakeSearchClient(
            [
                SearchResult(
                    title="Tencent earnings release",
                    url="https://www.tencent.com/en-us/investors/news/release.html",
                    snippet="Earnings release dated 2026-05-14.",
                )
            ]
        )
    )

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert evidence[0].published_at == datetime(2026, 5, 14, tzinfo=UTC)


def test_duplicate_ir_urls_are_deduped():
    provider = InvestorRelationsProvider(
        client=FakeSearchClient(
            [
                SearchResult(
                    title="Tencent presentation",
                    url="https://www.tencent.com/results.pdf",
                    snippet="Presentation 2026-05-14.",
                ),
                SearchResult(
                    title="Tencent presentation duplicate",
                    url="https://www.tencent.com/results.pdf",
                    snippet="Presentation duplicate 2026-05-14.",
                ),
            ]
        )
    )

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert len(evidence) == 1
