from step2quant.ingest.connectors import ConnectorRegistry
from step2quant.ingest.models import RawItem


class DummyConnector:
    name = "dummy"

    def fetch(self, state):
        return [RawItem(source_slug="dummy", external_id="1", url="https://x/a", title="A")]


def test_connector_registry_registers_and_fetches_items():
    registry = ConnectorRegistry()
    registry.register(DummyConnector())

    items = list(registry.fetch("dummy", state={}))

    assert items[0].source_slug == "dummy"
    assert items[0].title == "A"
