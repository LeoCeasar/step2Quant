from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class SourceDef:
    slug: str
    name: str
    adapter: str
    url: str | None = None
    enabled: bool = True
    params: dict = field(default_factory=dict)


def load_sources_from_yaml(path: Path) -> list[SourceDef]:
    raw = yaml.safe_load(path.read_text())
    out = []
    for entry in raw:
        out.append(
            SourceDef(
                slug=entry["slug"],
                name=entry["name"],
                adapter=entry["adapter"],
                url=entry.get("url"),
                enabled=entry.get("enabled", True),
                params=entry.get("params") or {},
            )
        )
    return out
