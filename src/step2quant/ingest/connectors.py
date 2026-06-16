from collections.abc import Iterable
from typing import Protocol

from step2quant.ingest.models import RawItem


class Connector(Protocol):
    name: str

    def fetch(self, state: dict) -> Iterable[RawItem]:
        ...


class ConnectorRegistry:
    def __init__(self) -> None:
        self._connectors: dict[str, Connector] = {}

    def register(self, connector: Connector) -> None:
        self._connectors[connector.name] = connector

    def fetch(self, name: str, state: dict) -> Iterable[RawItem]:
        if name not in self._connectors:
            raise KeyError(f"unknown connector: {name}")
        yield from self._connectors[name].fetch(state)

