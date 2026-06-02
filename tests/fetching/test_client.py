import httpx
import pytest

from step2quant.adapters.base import NeedsBrowser, RateLimited, SourceState
from step2quant.fetching.client import UA_POOL, FetchClient


def make_transport(responses):
    """responses is a list of (status, headers, body) tuples consumed in order."""
    it = iter(responses)

    def handler(request):
        status, headers, body = next(it)
        return httpx.Response(status, headers=headers, content=body)

    return httpx.MockTransport(handler)


def test_get_returns_ok_result_on_200():
    client = FetchClient(
        min_delay=0,
        max_delay=0,
        retry_attempts=1,
        transport=make_transport([(200, {"etag": '"abc"'}, b"hello")]),
    )
    r = client.get("https://x.com/")
    assert r.status == "ok"
    assert r.body == b"hello"
    assert r.etag == '"abc"'


def test_get_returns_not_modified_on_304():
    client = FetchClient(
        min_delay=0,
        max_delay=0,
        retry_attempts=1,
        transport=make_transport([(304, {}, b"")]),
    )
    r = client.get("https://x.com/", state=SourceState(etag='"abc"'))
    assert r.status == "not_modified"


def test_get_raises_needs_browser_on_403_with_cf():
    client = FetchClient(
        min_delay=0,
        max_delay=0,
        retry_attempts=1,
        transport=make_transport(
            [(403, {"server": "cloudflare", "cf-ray": "x"}, b"")]
        ),
    )
    with pytest.raises(NeedsBrowser):
        client.get("https://x.com/")


def test_get_raises_rate_limited_on_429():
    client = FetchClient(
        min_delay=0,
        max_delay=0,
        retry_attempts=1,
        transport=make_transport([(429, {"retry-after": "60"}, b"")]),
    )
    with pytest.raises(RateLimited) as ei:
        client.get("https://x.com/")
    assert ei.value.retry_after == 60.0


def test_ua_pool_has_multiple_real_uas():
    assert len(UA_POOL) >= 5
    assert all("Mozilla" in ua for ua in UA_POOL)


def test_etag_sent_when_state_has_etag():
    captured = {}

    def handler(req):
        captured["if_none_match"] = req.headers.get("if-none-match")
        captured["user_agent"] = req.headers.get("user-agent")
        return httpx.Response(200, content=b"")

    client = FetchClient(
        min_delay=0,
        max_delay=0,
        retry_attempts=1,
        transport=httpx.MockTransport(handler),
    )
    client.get(
        "https://x.com/",
        state=SourceState(etag='"v1"', last_modified="Mon, 01 Jun 2026 00:00:00 GMT"),
    )
    assert captured["if_none_match"] == '"v1"'
    assert captured["user_agent"] in UA_POOL


def test_proxy_passed_to_httpx_when_no_transport():
    """When proxy is given and transport is None, httpx.Client should get proxy=."""
    from unittest.mock import patch as mock_patch
    with mock_patch("step2quant.fetching.client.httpx.Client") as client_cls:
        FetchClient(min_delay=0, max_delay=0, proxy="http://127.0.0.1:7890")
        kwargs = client_cls.call_args.kwargs
        assert kwargs.get("proxy") == "http://127.0.0.1:7890"


def test_proxy_not_passed_when_transport_given():
    """Tests pass transport=MockTransport(...) — proxy must be silently ignored
    so tests can still exercise client logic with mock responses."""
    from unittest.mock import patch as mock_patch
    transport = httpx.MockTransport(lambda r: httpx.Response(200))
    with mock_patch("step2quant.fetching.client.httpx.Client") as client_cls:
        FetchClient(min_delay=0, max_delay=0,
                    proxy="http://127.0.0.1:7890", transport=transport)
        kwargs = client_cls.call_args.kwargs
        assert "proxy" not in kwargs


def test_retries_on_transport_error_then_succeeds():
    n = {"called": 0}

    def handler(req):
        n["called"] += 1
        if n["called"] < 3:
            raise httpx.ConnectError("boom")
        return httpx.Response(200, content=b"ok")

    client = FetchClient(
        min_delay=0,
        max_delay=0,
        retry_attempts=3,
        transport=httpx.MockTransport(handler),
    )
    r = client.get("https://x.com/")
    assert r.status == "ok"
    assert n["called"] == 3
