from datetime import UTC, datetime, timedelta

from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.sentiment import (
    SentimentEvidence,
    analyze_sentiment,
    apply_sentiment_to_recommendation,
    sentiment_is_expired,
)


def test_positive_and_negative_evidence_produce_net_sentiment_label():
    now = datetime(2026, 6, 25, tzinfo=UTC)
    summary = analyze_sentiment(
        [
            SentimentEvidence(
                source_type="sentiment_news",
                title="AI catalyst",
                tone="positive",
                score=0.8,
                observed_at=now - timedelta(days=1),
            ),
            SentimentEvidence(
                source_type="analyst_headline",
                title="Estimate cut",
                tone="negative",
                score=-0.2,
                observed_at=now - timedelta(days=2),
            ),
        ],
        now=now,
    )

    assert summary.sentiment_label == "positive"
    assert summary.score == 0.3
    assert summary.window_start == now - timedelta(days=30)
    assert summary.window_end == now


def test_conflicting_sentiment_records_contradictions():
    now = datetime(2026, 6, 25, tzinfo=UTC)
    summary = analyze_sentiment(
        [
            SentimentEvidence(
                source_type="sentiment_news",
                title="Product launch optimism",
                tone="positive",
                score=0.7,
                observed_at=now,
            ),
            SentimentEvidence(
                source_type="sentiment_news",
                title="Regulatory concern",
                tone="negative",
                score=-0.6,
                observed_at=now,
            ),
        ],
        now=now,
    )

    assert summary.contradictions == [
        "positive and negative sentiment evidence both present"
    ]


def test_sentiment_expires_after_configured_window():
    now = datetime(2026, 6, 25, tzinfo=UTC)
    summary = analyze_sentiment([], now=now, window_days=14)

    assert summary.expires_at == now + timedelta(days=14)
    assert sentiment_is_expired(summary, now=now + timedelta(days=15))


def test_final_recommendation_is_not_upgraded_solely_by_positive_sentiment():
    now = datetime(2026, 6, 25, tzinfo=UTC)
    summary = analyze_sentiment(
        [
            SentimentEvidence(
                source_type="sentiment_news",
                title="Strong short-term excitement",
                tone="positive",
                score=1.0,
                observed_at=now,
            )
        ],
        now=now,
    )

    assert apply_sentiment_to_recommendation("watch", summary) == "watch"
    assert AGENT_REGISTRY["market_sentiment"].role == "specialist"
