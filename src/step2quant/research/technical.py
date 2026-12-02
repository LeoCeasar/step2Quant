from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Protocol


class TechnicalBarsProvider(Protocol):
    def fetch_ohlcv(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
        limit: int = 120,
    ) -> list[dict]:
        ...


def _decimal_or_none(value) -> Decimal | None:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError):
        return None
    return result if result.is_finite() else None


def _fmt(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01")))


def _mean(values: list[Decimal]) -> Decimal:
    return sum(values, Decimal("0")) / Decimal(len(values))


def _rsi(closes: list[Decimal], period: int = 14) -> Decimal | None:
    if len(closes) <= period:
        return None
    changes = [closes[i] - closes[i - 1] for i in range(len(closes) - period, len(closes))]
    gains = [change for change in changes if change > 0]
    losses = [-change for change in changes if change < 0]
    avg_gain = sum(gains, Decimal("0")) / Decimal(period)
    avg_loss = sum(losses, Decimal("0")) / Decimal(period)
    if avg_loss == 0:
        return Decimal("100")
    relative_strength = avg_gain / avg_loss
    return Decimal("100") - (Decimal("100") / (Decimal("1") + relative_strength))


def analyze_technical_bars(bars: list[dict]) -> dict:
    parsed = []
    for item in bars:
        close = _decimal_or_none(item.get("close"))
        high = _decimal_or_none(item.get("high"))
        low = _decimal_or_none(item.get("low"))
        volume = _decimal_or_none(item.get("volume"))
        if close is None or high is None or low is None:
            continue
        parsed.append({"close": close, "high": high, "low": low, "volume": volume})

    if len(parsed) < 20:
        return {
            "status": "insufficient_data",
            "trend": "unknown",
            "support_level": None,
            "resistance_level": None,
            "stop_loss": None,
            "indicators": [],
            "summary": "技术面至少20根 OHLCV 才能计算入场区间、支撑压力和止损位。",
        }

    closes = [item["close"] for item in parsed]
    recent = parsed[-20:]
    ma20 = _mean(closes[-20:])
    ma60 = _mean(closes[-60:]) if len(closes) >= 60 else None
    current = closes[-1]
    support = min(item["low"] for item in recent)
    resistance = max(item["high"] for item in recent)
    stop_loss = support * Decimal("0.97")
    rsi14 = _rsi(closes, period=14)

    trend = "sideways"
    if ma60 is not None:
        if current > ma20 > ma60:
            trend = "uptrend"
        elif current < ma20 < ma60:
            trend = "downtrend"
    elif current > ma20:
        trend = "uptrend"
    elif current < ma20:
        trend = "downtrend"

    indicators = [{"name": "MA20", "value": _fmt(ma20)}]
    if ma60 is not None:
        indicators.append({"name": "MA60", "value": _fmt(ma60)})
    if rsi14 is not None:
        indicators.append({"name": "RSI14", "value": _fmt(rsi14)})

    return {
        "status": "ready",
        "trend": trend,
        "support_level": _fmt(support),
        "resistance_level": _fmt(resistance),
        "stop_loss": _fmt(stop_loss),
        "indicators": indicators,
        "summary": (
            f"当前价格 { _fmt(current) }，20日支撑 { _fmt(support) }，"
            f"压力 { _fmt(resistance) }，止损参考 { _fmt(stop_loss) }。"
        ),
    }
