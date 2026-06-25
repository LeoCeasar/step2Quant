from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, repr=False)
class ConnectorSpec:
    name: str
    connector_type: str
    enabled: bool = True
    url: str | None = None
    secret: str | None = None

    def __repr__(self) -> str:
        return (
            "ConnectorSpec("
            f"name={self.name!r}, connector_type={self.connector_type!r}, "
            f"enabled={self.enabled!r}, url={self.url!r}, secret=<redacted>)"
        )


@dataclass(frozen=True)
class ConnectorResult:
    payload: dict | list | None
    warning: str | None = None


class Connector(Protocol):
    def fetch(self, spec: ConnectorSpec) -> ConnectorResult:
        ...
