import httpx

from step2quant.research.connectors.base import ConnectorSpec
from step2quant.research.connectors.http_json import HttpJsonConnector


def test_http_json_connector_normalizes_payload():
    def handler(request):
        return httpx.Response(200, json={"metrics": [{"name": "revenue", "value": 100}]})

    connector = HttpJsonConnector(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    result = connector.fetch(
        ConnectorSpec(
            name="metrics",
            connector_type="http_json",
            url="https://example.com/metrics",
        )
    )

    assert result.payload == {"metrics": [{"name": "revenue", "value": 100}]}
    assert result.warning is None


def test_http_json_connector_failure_returns_warning():
    def handler(request):
        return httpx.Response(500, json={"error": "bad"})

    connector = HttpJsonConnector(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    result = connector.fetch(
        ConnectorSpec(
            name="metrics",
            connector_type="http_json",
            url="https://example.com/metrics",
        )
    )

    assert result.payload is None
    assert "500" in result.warning
