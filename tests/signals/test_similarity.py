from datetime import UTC, datetime

from step2quant.signals.similarity import cluster_candidate_key, token_similarity


def test_token_similarity_ignores_punctuation_differences():
    assert token_similarity("SEC approves Bitcoin ETF!", "sec approves bitcoin etf") == 100


def test_different_tickers_reduce_cluster_candidate_match():
    btc_key = cluster_candidate_key(
        "SEC approves spot ETF",
        datetime(2024, 1, 10, 10, tzinfo=UTC),
        "crypto_regulation",
        ["BTC"],
    )
    eth_key = cluster_candidate_key(
        "SEC approves spot ETF",
        datetime(2024, 1, 10, 11, tzinfo=UTC),
        "crypto_regulation",
        ["ETH"],
    )

    assert btc_key != eth_key


def test_same_story_within_48_hour_bucket_uses_same_candidate_key():
    first = cluster_candidate_key(
        "SEC approves Bitcoin ETF",
        datetime(2024, 1, 10, 10, tzinfo=UTC),
        "crypto_regulation",
        ["BTC"],
    )
    second = cluster_candidate_key(
        "SEC approves Bitcoin ETF!",
        datetime(2024, 1, 11, 9, tzinfo=UTC),
        "crypto_regulation",
        ["BTC"],
    )

    assert first == second
