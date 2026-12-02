from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from step2quant.research.evidence import EvidenceCandidate


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str
    published_at: datetime | None = None


class SearchClient(Protocol):
    def search(self, query: str, *, limit: int) -> list[SearchResult]:
        ...


def build_query_plan(
    *,
    subject_name: str,
    ticker: str | None,
    market: str | None,
    report_type: str = "company_deep_dive",
    now: datetime | None = None,
) -> list[str]:
    current_year = (now or datetime.now(UTC)).year
    tokens = [
        subject_name,
        ticker or "",
        market or "",
        report_type,
        str(current_year),
        "earnings annual report investor relations news",
    ]
    return [" ".join(token for token in tokens if token).strip()]


class WebSearchEvidenceProvider:
    def __init__(
        self,
        *,
        client: SearchClient,
        now: Callable[[], datetime] | None = None,
        limit: int = 5,
    ) -> None:
        self.client = client
        self._now = now or (lambda: datetime.now(UTC))
        self.limit = limit
        self.warnings: list[str] = []

    def search(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
        report_type: str = "company_deep_dive",
    ) -> list[EvidenceCandidate]:
        self.warnings = []
        retrieved_at = self._now()
        evidence: list[EvidenceCandidate] = []
        for query in build_query_plan(
            subject_name=subject_name,
            ticker=ticker,
            market=market,
            report_type=report_type,
            now=retrieved_at,
        ):
            try:
                results = self.client.search(query, limit=self.limit)
            except TimeoutError as exc:
                self.warnings.append(f"web_search timeout: {exc}")
                continue

            for result in results:
                evidence.append(
                    EvidenceCandidate(
                        source_type="news_search",
                        title=result.title,
                        url=result.url,
                        published_at=result.published_at,
                        retrieved_at=retrieved_at,
                        claim=result.snippet,
                        confidence="medium",
                    )
                )
        return evidence
