from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

import httpx

from step2quant.research.providers.financial_metrics import FinancialMetricRecord

# market code -> Financial Modeling Prep symbol suffix
_MARKET_SUFFIX = {"HK": ".HK", "SZ": ".SZ", "SH": ".SS", "SS": ".SS"}

# FMP quote field -> our canonical metric name
_METRIC_FIELDS = (
    ("price", "price"),
    ("marketCap", "market_cap"),
    ("pe", "pe"),
    ("eps", "eps"),
)


def _to_timestamp(value) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(value), tz=UTC)
    except (TypeError, ValueError, OSError):
        return None


class FMPMetricClient:
    """FinancialMetricClient backed by the Financial Modeling Prep ``/stable`` API.

    Pulls a single quote for the subject's ticker and emits the headline
    valuation metrics (price, market cap, P/E, EPS) as ``FinancialMetricRecord``.
    """

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://financialmodelingprep.com/stable",
        timeout: float = 30.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._client = http_client or httpx.Client(timeout=timeout)

    def _symbol(self, ticker: str, market: str | None) -> str:
        symbol = ticker.strip().upper()
        suffix = _MARKET_SUFFIX.get((market or "").upper(), "")
        if suffix and not symbol.endswith(suffix):
            symbol = f"{symbol}{suffix}"
        return symbol

    def fetch_metrics(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
    ) -> list[FinancialMetricRecord]:
        if not ticker:
            return []
        symbol = self._symbol(ticker, market)
        response = self._client.get(
            f"{self.base_url}/quote",
            params={"symbol": symbol},
            headers={"apikey": self.api_key},
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, list) or not data:
            return []
        row = data[0]
        name = row.get("name") or subject_name or symbol
        source_url = f"https://financialmodelingprep.com/financial-summary/{symbol}"
        published_at = _to_timestamp(row.get("timestamp"))

        records: list[FinancialMetricRecord] = []
        for field, metric_name in _METRIC_FIELDS:
            value = row.get(field)
            if value is None:
                continue
            try:
                Decimal(str(value))
            except InvalidOperation:
                continue
            records.append(
                FinancialMetricRecord(
                    metric_name=metric_name,
                    metric_value=str(value),
                    metric_unit="",
                    source_url=source_url,
                    source_title=f"{name} — Financial Modeling Prep",
                    published_at=published_at,
                    confidence="high",
                )
            )
        return records

    def fetch_ohlcv(
        self,
        *,
        subject_name: str,
        ticker: str | None,
        market: str | None,
        limit: int = 120,
    ) -> list[dict]:
        if not ticker:
            return []
        symbol = self._symbol(ticker, market)
        response = self._client.get(
            f"{self.base_url}/historical-price-eod/full",
            params={"symbol": symbol},
            headers={"apikey": self.api_key},
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, list):
            return []
        rows = []
        for row in data:
            if not isinstance(row, dict):
                continue
            rows.append(
                {
                    "date": row.get("date"),
                    "open": str(row.get("open")),
                    "high": str(row.get("high")),
                    "low": str(row.get("low")),
                    "close": str(row.get("close")),
                    "volume": str(row.get("volume")),
                }
            )
        rows = sorted(rows, key=lambda item: item.get("date") or "")
        if limit > 0:
            rows = rows[-limit:]
        return rows
