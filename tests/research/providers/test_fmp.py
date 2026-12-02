import httpx
import pytest

from step2quant.research.providers.fmp import FMPMetricClient


def _client(handler) -> FMPMetricClient:
    return FMPMetricClient(
        api_key="fmp-test",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def _quote_handler(captured):
    def handler(request):
        captured["url"] = str(request.url)
        return httpx.Response(
            200,
            json=[
                {
                    "symbol": "0700.HK",
                    "name": "Tencent Holdings Limited",
                    "price": 420.5,
                    "marketCap": 3800000000000,
                    "pe": 22.1,
                    "eps": 19.0,
                    "timestamp": 1750000000,
                }
            ],
        )

    return handler


def test_fetch_metrics_maps_quote_fields_to_records():
    captured = {}
    records = _client(_quote_handler(captured)).fetch_metrics(
        subject_name="Tencent", ticker="0700", market="HK"
    )

    assert "symbol=0700.HK" in captured["url"]
    assert "apikey=" not in captured["url"]
    by_name = {r.metric_name: r for r in records}
    assert by_name["price"].metric_value == "420.5"
    assert by_name["eps"].metric_value == "19.0"
    assert by_name["pe"].metric_value == "22.1"
    assert "market_cap" in by_name
    assert by_name["eps"].source_url.endswith("0700.HK")
    assert by_name["eps"].confidence == "high"
    assert by_name["eps"].published_at is not None


def test_fetch_metrics_without_ticker_returns_empty():
    def handler(request):  # pragma: no cover - should not be called
        raise AssertionError("must not call FMP without a ticker")

    assert _client(handler).fetch_metrics(
        subject_name="Tencent", ticker=None, market="HK"
    ) == []


def test_fetch_metrics_empty_payload_returns_empty():
    def handler(request):
        return httpx.Response(200, json=[])

    assert _client(handler).fetch_metrics(
        subject_name="Tencent", ticker="0700", market="HK"
    ) == []


def test_fetch_metrics_skips_non_numeric_fields():
    def handler(request):
        return httpx.Response(
            200,
            json=[{"symbol": "AAPL", "name": "Apple", "price": "N/A", "eps": 6.1}],
        )

    records = _client(handler).fetch_metrics(
        subject_name="Apple", ticker="AAPL", market="US"
    )
    names = {r.metric_name for r in records}
    assert "eps" in names
    assert "price" not in names


def test_fetch_ohlcv_maps_historical_eod_rows_to_oldest_first_limit():
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        return httpx.Response(
            200,
            json=[
                {
                    "symbol": "0700.HK",
                    "date": "2026-01-03",
                    "open": 103,
                    "high": 104,
                    "low": 102,
                    "close": 103.5,
                    "volume": 3000,
                },
                {
                    "symbol": "0700.HK",
                    "date": "2026-01-01",
                    "open": 100,
                    "high": 101,
                    "low": 99,
                    "close": 100.5,
                    "volume": 1000,
                },
                {
                    "symbol": "0700.HK",
                    "date": "2026-01-02",
                    "open": 102,
                    "high": 103,
                    "low": 101,
                    "close": 102.5,
                    "volume": 2000,
                },
            ],
        )

    rows = _client(handler).fetch_ohlcv(
        subject_name="Tencent", ticker="0700", market="HK", limit=2
    )

    assert "/historical-price-eod/full" in captured["url"]
    assert "symbol=0700.HK" in captured["url"]
    assert "apikey=" not in captured["url"]
    assert [row["date"] for row in rows] == ["2026-01-02", "2026-01-03"]
    assert rows[0]["close"] == "102.5"


def test_fetch_ohlcv_without_ticker_returns_empty():
    def handler(request):  # pragma: no cover - should not be called
        raise AssertionError("must not call FMP without a ticker")

    assert _client(handler).fetch_ohlcv(
        subject_name="Tencent", ticker=None, market="HK"
    ) == []


@pytest.mark.parametrize("method", ["fetch_metrics", "fetch_ohlcv"])
def test_failed_request_keeps_api_key_out_of_urls_and_errors(method):
    captured = {}

    def handler(request):
        captured["request"] = request
        return httpx.Response(429)

    with pytest.raises(httpx.HTTPStatusError) as error:
        fetch = getattr(_client(handler), method)
        fetch(subject_name="Apple", ticker="AAPL", market="US")

    request = captured["request"]
    assert "apikey" not in request.url.params
    assert request.headers["apikey"] == "fmp-test"
    assert "fmp-test" not in str(error.value)
