from step2quant.classification.rules import classify_title


def test_classify_title_detects_crypto_regulation():
    result = classify_title("SEC approves spot Bitcoin ETF")

    assert result.category == "crypto_regulation"
    assert result.confidence > 0
