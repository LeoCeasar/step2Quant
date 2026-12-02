from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class SentimentEvidence:
    source_type: str
    title: str
    tone: str
    score: float
    observed_at: datetime
    claim: str = ""


@dataclass(frozen=True)
class SentimentSummary:
    sentiment_label: str
    score: float
    drivers: list[str]
    contradictions: list[str]
    window_start: datetime
    window_end: datetime
    expires_at: datetime


def analyze_sentiment(
    evidence: list[SentimentEvidence],
    *,
    now: datetime,
    window_days: int = 30,
) -> SentimentSummary:
    window_start = now - timedelta(days=window_days)
    windowed = [
        item for item in evidence if window_start <= item.observed_at <= now
    ]
    score = round(sum(item.score for item in windowed) / len(windowed), 2) if windowed else 0.0
    tones = {item.tone for item in windowed}
    contradictions = []
    if "positive" in tones and "negative" in tones:
        contradictions.append("positive and negative sentiment evidence both present")

    return SentimentSummary(
        sentiment_label=_label_for_score(score),
        score=score,
        drivers=[item.title for item in windowed if item.tone != "neutral"],
        contradictions=contradictions,
        window_start=window_start,
        window_end=now,
        expires_at=now + timedelta(days=window_days),
    )


def sentiment_is_expired(summary: SentimentSummary, *, now: datetime) -> bool:
    return now > summary.expires_at


def apply_sentiment_to_recommendation(
    base_recommendation: str,
    summary: SentimentSummary,
) -> str:
    return base_recommendation


def _label_for_score(score: float) -> str:
    if score > 0.15:
        return "positive"
    if score < -0.15:
        return "negative"
    return "neutral"
