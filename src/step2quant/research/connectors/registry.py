from __future__ import annotations

import logging

from step2quant.research.connectors.base import Connector, ConnectorResult, ConnectorSpec
from step2quant.research.connectors.http_json import HttpJsonConnector
from step2quant.research.connectors.mcp_stub import McpStubConnector

LOGGER = logging.getLogger(__name__)


class ConnectorRegistry:
    def __init__(self, connectors: dict[str, Connector] | None = None) -> None:
        self._specs: dict[str, ConnectorSpec] = {}
        self._connectors = connectors or {
            "http_json": HttpJsonConnector(),
            "mcp_stub": McpStubConnector(),
        }

    def register(self, spec: ConnectorSpec) -> None:
        self._specs[spec.name] = spec

    def get(self, name: str) -> ConnectorSpec:
        try:
            return self._specs[name]
        except KeyError:
            raise ValueError(f"unknown connector: {name}") from None

    def enabled_connectors(self) -> list[ConnectorSpec]:
        return [spec for spec in self._specs.values() if spec.enabled]

    def run_connector(self, name: str) -> ConnectorResult:
        spec = self.get(name)
        if not spec.enabled:
            return ConnectorResult(payload=None, warning=f"{name} is disabled")

        connector = self._connectors.get(spec.connector_type)
        if connector is None:
            return ConnectorResult(
                payload=None,
                warning=f"{name} connector type unsupported: {spec.connector_type}",
            )
        result = connector.fetch(spec)
        if result.warning:
            LOGGER.warning("research connector failed", extra={"connector_name": spec.name})
        return result
