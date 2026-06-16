from step2quant.signals.canonical import canonical_url, fingerprint_text, normalize_title


def test_canonical_url_removes_tracking_params_and_fragment():
    url = "HTTPS://Example.com/news/a/?utm_source=x&b=2&utm_campaign=y#section"

    assert canonical_url(url) == "https://example.com/news/a?b=2"


def test_canonical_url_normalizes_trailing_slash():
    assert canonical_url("https://example.com/news/a/") == "https://example.com/news/a"
    assert canonical_url("https://example.com/") == "https://example.com/"


def test_normalize_title_ignores_case_and_punctuation():
    assert normalize_title("SEC Approves Bitcoin ETF!") == "sec approves bitcoin etf"


def test_fingerprint_text_is_stable_for_equivalent_titles():
    assert fingerprint_text("SEC Approves Bitcoin ETF!") == fingerprint_text(
        "sec approves bitcoin etf"
    )
