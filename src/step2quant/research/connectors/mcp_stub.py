from __future__ import annotations

from step2quant.research.connectors.base import ConnectorResult, ConnectorSpec


class McpStubConnector:
    def fetch(self, spec: ConnectorSpec) -> ConnectorResult:
        return ConnectorResult(payload=None, warning="mcp connector unsupported runtime")
