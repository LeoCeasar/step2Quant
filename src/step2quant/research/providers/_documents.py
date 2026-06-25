from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime

from step2quant.research.evidence import EvidenceCandidate
from step2quant.research.providers.web_search import SearchClient, SearchResult

DATE_PATTERN = re.compile(r"\b(20\d{2})[-/](\d{1,2})[-/](\d{1,2})\b")


def parse_document_date(*values: str) -> datetime | None:
    for value in values:
        match = DATE_PATTERN.search(value)
        if match:
            year, month, day = (int(part) for part in match.groups())
            return datetime(year, month, day, tzinfo=UTC)
    return None


class SearchBackedDocumentProvider:
    def __init__(
        self,
        *,
        client: SearchClient,
        source_type: str,
        query_suffix: str,
        missing_date_label: str,
        now: Callable[[], datetime] | None = None,
        limit: int = 5,
    ) -> None:
        self.client = client
        self.source_type = source_type
        self.query_suffix = query_suffix
        self.missing_date_label = missing_date_label
        self._now = now or (lambda: datetime.now(UTC))
        self.limit = limit
        self.warnings: list[str] = []

    def search(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
    ) -> list[EvidenceCandidate]:
        self.warnings = []
        retrieved_at = self._now()
        results = self.client.search(
            " ".join(
                token
                for token in [
                    subject_name,
                    ticker or "",
                    market or "",
                    self.query_suffix,
                    str(retrieved_at.year),
                ]
                if token
            ),
            limit=self.limit,
        )
        return self._normalize_results(results, retrieved_at)

    def _normalize_results(
        self,
        results: list[SearchResult],
        retrieved_at: datetime,
    ) -> list[EvidenceCandidate]:
        evidence: list[EvidenceCandidate] = []
        seen_urls: set[str] = set()
        for result in results:
            if result.url in seen_urls:
                continue
            seen_urls.add(result.url)

            published_at = result.published_at or parse_document_date(
                result.title,
                result.snippet,
                result.url,
            )
            if published_at is None:
                self.warnings.append(f"{self.missing_date_label}: {result.url}")

            evidence.append(
                EvidenceCandidate(
                    source_type=self.source_type,
                    title=result.title,
                    url=result.url,
                    published_at=published_at,
                    retrieved_at=retrieved_at,
                    claim=result.snippet,
                    confidence="high",
                )
            )
        return evidence
