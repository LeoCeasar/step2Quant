from datetime import UTC, datetime

from step2quant.research.evidence import (
    EvidenceCandidate,
    FakeEvidenceProvider,
    collect_external_evidence,
)


def test_collect_external_evidence_uses_provider_results_before_local_context():
    provider = FakeEvidenceProvider(
        [
            EvidenceCandidate(
                source_type="official_filing",
                title="Tencent 2025 Annual Results",
                url="https://example.com/tencent-2025-results",
                claim="Tencent disclosed 2025 annual revenue and profit.",
                published_at=datetime(2026, 3, 20, tzinfo=UTC),
                retrieved_at=datetime(2026, 6, 25, tzinfo=UTC),
                confidence="high",
            ),
            EvidenceCandidate(
                source_type="sentiment_news",
                title="Analysts discuss Tencent AI spending",
                url="https://example.com/tencent-ai-spending",
                claim="Recent headlines focus on AI capex and margin pressure.",
                published_at=datetime(2026, 6, 20, tzinfo=UTC),
                retrieved_at=datetime(2026, 6, 25, tzinfo=UTC),
                confidence="medium",
            ),
        ]
    )

    items = collect_external_evidence(
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        providers=[provider],
        include_local_context=False,
    )

    assert [item.source_type for item in items] == ["official_filing", "sentiment_news"]
    assert items[0].confidence == "high"
    assert items[0].url.startswith("https://")


def test_collect_external_evidence_surfaces_provider_warnings():
    class WarningProvider:
        warnings = ["市值校验：price×shares 与披露不符"]

        def search(self, *, subject_name, ticker, market):
            return []

    warnings: list[str] = []
    collect_external_evidence(
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        providers=[WarningProvider()],
        include_local_context=False,
        warnings=warnings,
    )

    assert "市值校验：price×shares 与披露不符" in warnings
