from __future__ import annotations

import httpx

from step2quant.research.connectors.base import ConnectorResult, ConnectorSpec


class HttpJsonConnector:
    def __init__(self, *, http_client: httpx.Client | None = None) -> None:
        self.http_client = http_client or httpx.Client(timeout=20)

    def fetch(self, spec: ConnectorSpec) -> ConnectorResult:
        if not spec.url:
            return ConnectorResult(payload=None, warning=f"{spec.name} missing URL")
        try:
            response = self.http_client.get(spec.url)
            response.raise_for_status()
            return ConnectorResult(payload=response.json())
        except Exception as exc:
            return ConnectorResult(payload=None, warning=f"{spec.name} failed: {exc}")
