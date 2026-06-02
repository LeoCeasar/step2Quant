from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Literal

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from step2quant.adapters.base import NeedsBrowser, RateLimited, SourceState

# fmt: off
UA_POOL = [
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5)"
        " AppleWebKit/605.1.15 (KHTML, like Gecko)"
        " Version/17.5 Safari/605.1.15"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
        " AppleWebKit/537.36 (KHTML, like Gecko)"
        " Chrome/126.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:127.0)"
        " Gecko/20100101 Firefox/127.0"
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        " AppleWebKit/537.36 (KHTML, like Gecko)"
        " Chrome/126.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (X11; Linux x86_64)"
        " AppleWebKit/537.36 (KHTML, like Gecko)"
        " Chrome/126.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X)"
        " AppleWebKit/605.1.15 (KHTML, like Gecko)"
        " Version/17.5 Mobile/15E148 Safari/604.1"
    ),
]
# fmt: on


@dataclass
class FetchResult:
    status: Literal["ok", "not_modified"]
    body: bytes = b""
    etag: str | None = None
    last_modified: str | None = None


def _is_cloudflare_block(resp: httpx.Response) -> bool:
    server = resp.headers.get("server", "").lower()
    if "cloudflare" in server:
        return True
    if resp.headers.get("cf-ray"):
        return True
    return resp.status_code in (403, 503) and b"Just a moment" in resp.content[:2048]


class FetchClient:
    def __init__(
        self,
        *,
        min_delay: float = 3.0,
        max_delay: float = 15.0,
        timeout: float = 30.0,
        retry_attempts: int = 3,
        proxy: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ):
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.retry_attempts = retry_attempts
        client_kwargs: dict = dict(
            timeout=timeout,
            follow_redirects=True,
            http2=True,
            transport=transport,
        )
        # Proxy supersedes transport in real runs; tests pass transport and skip proxy.
        # Use STEP2QUANT_HTTPS_PROXY to bypass GFW for blogspot.com / aleablog.com etc.
        if proxy and transport is None:
            client_kwargs["proxy"] = proxy
        self._client = httpx.Client(**client_kwargs)

    def get(self, url: str, state: SourceState | None = None) -> FetchResult:
        retryer = retry(
            stop=stop_after_attempt(self.retry_attempts),
            wait=wait_exponential_jitter(initial=2, max=30),
            retry=retry_if_exception_type((httpx.TransportError,)),
            reraise=True,
        )
        return retryer(self._get_once)(url, state)

    def _get_once(self, url: str, state: SourceState | None) -> FetchResult:
        if self.min_delay > 0 or self.max_delay > 0:
            time.sleep(random.uniform(self.min_delay, self.max_delay))
        headers = {
            "User-Agent": random.choice(UA_POOL),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-Mode": "navigate",
        }
        if state and state.etag:
            headers["If-None-Match"] = state.etag
        if state and state.last_modified:
            headers["If-Modified-Since"] = state.last_modified

        resp = self._client.get(url, headers=headers)
        if resp.status_code == 304:
            return FetchResult(status="not_modified")
        if resp.status_code == 429:
            ra = resp.headers.get("retry-after")
            raise RateLimited(float(ra) if ra else None)
        if resp.status_code in (403, 503) and _is_cloudflare_block(resp):
            raise NeedsBrowser()
        resp.raise_for_status()
        return FetchResult(
            status="ok",
            body=resp.content,
            etag=resp.headers.get("etag"),
            last_modified=resp.headers.get("last-modified"),
        )

    def close(self) -> None:
        self._client.close()
