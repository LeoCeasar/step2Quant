from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Protocol

from step2quant.research.evidence import EvidenceCandidate


@dataclass(frozen=True)
class FinancialMetricRecord:
    metric_name: str
    metric_value: str
    metric_unit: str
    source_url: str
    source_title: str
    published_at: datetime | None = None
    confidence: str = "medium"


@dataclass(frozen=True)
class MetricValidationResult:
    warnings: list[dict[str, str]]


class FinancialMetricClient(Protocol):
    def fetch_metrics(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
    ) -> list[FinancialMetricRecord]:
        ...


def _format_metric_warning(warning: dict[str, str]) -> str:
    metric = warning.get("metric_name", "?")
    reason = warning.get("reason", "unknown")
    detail = ", ".join(
        f"{k}={v}" for k, v in warning.items() if k not in {"metric_name", "reason"}
    )
    return f"财务指标[{metric}] {reason}" + (f" ({detail})" if detail else "")


class FinancialMetricsProvider:
    def __init__(self, *, client: FinancialMetricClient) -> None:
        self.client = client
        self.warnings: list[str] = []

    def search(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
    ) -> list[EvidenceCandidate]:
        records = self.client.fetch_metrics(
            subject_name=subject_name,
            ticker=ticker,
            market=market,
        )
        self.warnings = [
            _format_metric_warning(w) for w in validate_metric_sources(records).warnings
        ]
        retrieved_at = datetime.now(UTC)
        return [
            EvidenceCandidate(
                source_type="financial_data",
                title=record.source_title,
                url=record.source_url,
                published_at=record.published_at,
                retrieved_at=retrieved_at,
                claim=(
                    f"{record.metric_name}: {record.metric_value} "
                    f"{record.metric_unit}".strip()
                ),
                confidence=record.confidence,
                metric_name=record.metric_name,
                metric_value=record.metric_value,
                metric_unit=record.metric_unit,
            )
            for record in records
        ]


def validate_metric_sources(
    records: list[FinancialMetricRecord],
    *,
    tolerance: Decimal = Decimal("0.05"),
) -> MetricValidationResult:
    grouped: dict[tuple[str, str], list[FinancialMetricRecord]] = defaultdict(list)
    for record in records:
        grouped[(record.metric_name, record.metric_unit)].append(record)

    warnings: list[dict[str, str]] = []
    for (metric_name, _unit), metric_records in grouped.items():
        if len(metric_records) < 2:
            warnings.append(
                {
                    "metric_name": metric_name,
                    "reason": "insufficient_sources",
                    "source_count": str(len(metric_records)),
                }
            )
            continue

        values = [_to_decimal(record.metric_value) for record in metric_records]
        if any(value is None for value in values):
            warnings.append({"metric_name": metric_name, "reason": "non_numeric_metric"})
            continue

        numeric_values = [value for value in values if value is not None]
        min_value = min(numeric_values)
        max_value = max(numeric_values)
        if min_value == 0:
            continue

        variance = (max_value - min_value) / abs(min_value)
        if variance > tolerance:
            warnings.append(
                {
                    "metric_name": metric_name,
                    "reason": "metric_variance",
                    "min_value": _decimal_to_plain_string(min_value),
                    "max_value": _decimal_to_plain_string(max_value),
                    "variance_pct": f"{(variance * Decimal('100')):.2f}",
                }
            )

    return MetricValidationResult(warnings=warnings)


def manual_market_cap_metric(
    *,
    price: Decimal,
    shares: Decimal,
    currency: str,
    source_url: str,
    source_title: str,
) -> FinancialMetricRecord:
    return FinancialMetricRecord(
        metric_name="market_cap",
        metric_value=_decimal_to_plain_string(price * shares),
        metric_unit=currency,
        source_url=source_url,
        source_title=source_title,
        confidence="high",
    )


def _to_decimal(value: str) -> Decimal | None:
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _decimal_to_plain_string(value: Decimal) -> str:
    return format(value.normalize(), "f")
