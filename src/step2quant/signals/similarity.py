"""Lightweight title similarity and cluster-key utilities."""

from __future__ import annotations

from datetime import datetime
from difflib import SequenceMatcher

from step2quant.signals.canonical import fingerprint_text, normalize_title


def token_similarity(a: str, b: str) -> int:
    left = normalize_title(a)
    right = normalize_title(b)
    if not left and not right:
        return 100
    if not left or not right:
        return 0
    if left == right:
        return 100

    left_tokens = set(left.split())
    right_tokens = set(right.split())
    token_score = 0
    if left_tokens or right_tokens:
        token_score = int(100 * len(left_tokens & right_tokens) / len(left_tokens | right_tokens))
    sequence_score = int(100 * SequenceMatcher(None, left, right).ratio())
    return max(token_score, sequence_score)


def cluster_candidate_key(
    title: str,
    published_at: datetime | None,
    category: str,
    tickers: list[str],
) -> str:
    _ = published_at
    ticker_key = ",".join(sorted(ticker.upper() for ticker in tickers)) or "none"
    title_key = fingerprint_text(title)[:16]
    return f"{category}:{ticker_key}:{title_key}"
