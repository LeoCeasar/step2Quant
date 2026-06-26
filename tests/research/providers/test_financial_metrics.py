from decimal import Decimal

from step2quant.research.providers.financial_metrics import (
    FinancialMetricRecord,
    FinancialMetricsProvider,
    manual_market_cap_metric,
    validate_metric_sources,
)


class FakeMetricClient:
    def __init__(self, records):
        self.records = records

    def fetch_metrics(self, *, subject_name, ticker, market):
        return self.records


def test_metric_records_normalize_into_evidence_candidates_with_metric_fields():
    provider = FinancialMetricsProvider(
        client=FakeMetricClient(
            [
                FinancialMetricRecord(
                    metric_name="revenue",
                    metric_value="609000000000",
                    metric_unit="CNY",
                    source_url="https://example.com/financials",
                    source_title="Tencent financials",
                )
            ]
        )
    )

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert len(evidence) == 1
    assert evidence[0].source_type == "financial_data"
    assert evidence[0].metric_name == "revenue"
    assert evidence[0].metric_value == "609000000000"
    assert evidence[0].metric_unit == "CNY"
    assert evidence[0].url == "https://example.com/financials"


def test_provider_warnings_are_plain_strings_for_audit_notes():
    # A single-source metric triggers an "insufficient_sources" validation warning.
    # The provider must expose warnings as strings (they become ResearchAudit.notes).
    provider = FinancialMetricsProvider(
        client=FakeMetricClient(
            [
                FinancialMetricRecord(
                    metric_name="eps",
                    metric_value="19.0",
                    metric_unit="",
                    source_url="https://example.com/q",
                    source_title="FMP",
                )
            ]
        )
    )

    provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert provider.warnings
    assert all(isinstance(w, str) for w in provider.warnings)
    assert any("eps" in w for w in provider.warnings)


def test_two_matching_metric_sources_pass_cross_validation():
    result = validate_metric_sources(
        [
            FinancialMetricRecord(
                metric_name="revenue",
                metric_value="100",
                metric_unit="USD",
                source_url="https://source-a.example",
                source_title="Source A",
            ),
            FinancialMetricRecord(
                metric_name="revenue",
                metric_value="103",
                metric_unit="USD",
                source_url="https://source-b.example",
                source_title="Source B",
            ),
        ],
        tolerance=Decimal("0.05"),
    )

    assert result.warnings == []


def test_two_materially_different_values_produce_warning_payload():
    result = validate_metric_sources(
        [
            FinancialMetricRecord(
                metric_name="net_income",
                metric_value="100",
                metric_unit="USD",
                source_url="https://source-a.example",
                source_title="Source A",
            ),
            FinancialMetricRecord(
                metric_name="net_income",
                metric_value="130",
                metric_unit="USD",
                source_url="https://source-b.example",
                source_title="Source B",
            ),
        ],
        tolerance=Decimal("0.05"),
    )

    assert result.warnings == [
        {
            "metric_name": "net_income",
            "reason": "metric_variance",
            "min_value": "100",
            "max_value": "130",
            "variance_pct": "30.00",
        }
    ]


def test_market_cap_can_be_represented_as_manually_verified_price_times_shares():
    record = manual_market_cap_metric(
        price=Decimal("380"),
        shares=Decimal("9580000000"),
        currency="HKD",
        source_url="https://example.com/quote-and-shares",
        source_title="Manual price times shares check",
    )

    assert record.metric_name == "market_cap"
    assert record.metric_value == "3640400000000"
    assert record.metric_unit == "HKD"
    assert record.source_url == "https://example.com/quote-and-shares"
