from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class EvidenceCandidate:
    source_type: str
    title: str
    claim: str
    url: str | None = None
    article_id: UUID | None = None
    cluster_id: UUID | None = None
    card_id: UUID | None = None
    event_id: UUID | None = None
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    confidence: str = "medium"
    metric_name: str | None = None
    metric_value: str | None = None
    metric_unit: str | None = None


class EvidenceProvider(Protocol):
    def search(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
    ) -> list[EvidenceCandidate]:
        ...


class FakeEvidenceProvider:
    def __init__(self, items: list[EvidenceCandidate]) -> None:
        self.items = items

    def search(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
    ) -> list[EvidenceCandidate]:
        return self.items


def collect_external_evidence(
    *,
    subject_name: str,
    ticker: str | None,
    market: str | None,
    providers: list[EvidenceProvider],
    include_local_context: bool = True,
    warnings: list[str] | None = None,
) -> list[EvidenceCandidate]:
    items: list[EvidenceCandidate] = []
    now = datetime.now(UTC)
    for provider in providers:
        try:
            provider_items = provider.search(
                subject_name=subject_name,
                ticker=ticker,
                market=market,
            )
        except Exception as exc:
            if warnings is not None:
                warnings.append(f"{provider.__class__.__name__} failed: {exc}")
            continue
        if warnings is not None:
            warnings.extend(getattr(provider, "warnings", []) or [])
        for item in provider_items:
            retrieved_at = item.retrieved_at or now
            items.append(
                EvidenceCandidate(
                    source_type=item.source_type,
                    title=item.title,
                    claim=item.claim,
                    url=item.url,
                    article_id=item.article_id,
                    cluster_id=item.cluster_id,
                    card_id=item.card_id,
                    event_id=item.event_id,
                    published_at=item.published_at,
                    retrieved_at=retrieved_at,
                    confidence=item.confidence,
                    metric_name=item.metric_name,
                    metric_value=item.metric_value,
                    metric_unit=item.metric_unit,
                )
            )
    return items
