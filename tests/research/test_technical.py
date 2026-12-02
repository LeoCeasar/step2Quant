from step2quant.research.technical import analyze_technical_bars


def _bar(day: int, close: float) -> dict:
    return {
        "date": f"2026-01-{(day % 28) + 1:02d}",
        "open": close - 0.5,
        "high": close + 1,
        "low": close - 1,
        "close": close,
        "volume": 1000 + day,
    }


def test_analyze_technical_bars_computes_trend_levels_and_indicators():
    bars = [_bar(day, 80 + day) for day in range(60)]

    result = analyze_technical_bars(bars)

    assert result["status"] == "ready"
    assert result["trend"] == "uptrend"
    assert result["support_level"] == "119.00"
    assert result["resistance_level"] == "140.00"
    assert result["stop_loss"] == "115.43"
    assert {"name": "MA20", "value": "129.50"} in result["indicators"]
    assert {"name": "MA60", "value": "109.50"} in result["indicators"]
    assert {"name": "RSI14", "value": "100.00"} in result["indicators"]


def test_analyze_technical_bars_requires_enough_history():
    result = analyze_technical_bars([_bar(day, 100 + day) for day in range(5)])

    assert result["status"] == "insufficient_data"
    assert "至少20根" in result["summary"]
