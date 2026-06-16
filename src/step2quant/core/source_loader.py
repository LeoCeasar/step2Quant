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
    source_type: str = "other"
    region: str | None = None
    asset_scope: list[str] = field(default_factory=list)
    reliability_weight: int = 5
    legal_mode: str = "metadata"
    priority: int = 50
    poll_interval_minutes: int = 1440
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
                source_type=entry.get("source_type", "other"),
                region=entry.get("region"),
                asset_scope=entry.get("asset_scope") or [],
                reliability_weight=entry.get("reliability_weight", 5),
                legal_mode=entry.get("legal_mode", "metadata"),
                priority=entry.get("priority", 50),
                poll_interval_minutes=entry.get("poll_interval_minutes", 1440),
                params=entry.get("params") or {},
            )
        )
    return out
