import logging

import pytest

from step2quant.research.connectors.base import ConnectorSpec
from step2quant.research.connectors.mcp_stub import McpStubConnector
from step2quant.research.connectors.registry import ConnectorRegistry


def test_registry_can_register_and_retrieve_connector_by_name():
    registry = ConnectorRegistry()
    spec = ConnectorSpec(name="public_metrics", connector_type="http_json", enabled=True)

    registry.register(spec)

    assert registry.get("public_metrics") == spec


def test_disabled_connector_is_not_used():
    registry = ConnectorRegistry()
    registry.register(ConnectorSpec(name="disabled", connector_type="http_json", enabled=False))

    assert registry.enabled_connectors() == []


def test_connector_failure_becomes_provider_warning_not_crash():
    registry = ConnectorRegistry()
    registry.register(ConnectorSpec(name="bad", connector_type="mcp_stub", enabled=True))

    result = registry.run_connector("bad")

    assert result.payload is None
    assert "unsupported runtime" in result.warning


def test_mcp_stub_returns_clear_unsupported_runtime_error():
    result = McpStubConnector().fetch(ConnectorSpec(name="mcp", connector_type="mcp_stub"))

    assert result.warning == "mcp connector unsupported runtime"


def test_secret_values_do_not_appear_in_logs_or_results(caplog):
    registry = ConnectorRegistry()
    registry.register(
        ConnectorSpec(
            name="secret",
            connector_type="mcp_stub",
            enabled=True,
            secret="SHOULD_NOT_APPEAR",
        )
    )

    with caplog.at_level(logging.WARNING):
        result = registry.run_connector("secret")

    assert "SHOULD_NOT_APPEAR" not in caplog.text
    assert "SHOULD_NOT_APPEAR" not in str(result)


def test_unknown_connector_raises_clear_error():
    with pytest.raises(ValueError, match="unknown connector"):
        ConnectorRegistry().get("missing")
