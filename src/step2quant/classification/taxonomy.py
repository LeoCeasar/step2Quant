from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class CategoryDef:
    slug: str
    name_zh: str
    asset_scope: list[str]
    event_type: str
    regime_weight: int
    keywords: list[str] = field(default_factory=list)


def load_category_taxonomy(path: str | Path) -> dict[str, CategoryDef]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    categories = raw.get("categories", {})
    return {slug: _category_from_raw(slug, value or {}) for slug, value in categories.items()}


def _category_from_raw(slug: str, raw: dict[str, Any]) -> CategoryDef:
    return CategoryDef(
        slug=slug,
        name_zh=str(raw["name_zh"]),
        asset_scope=list(raw.get("asset_scope", [])),
        event_type=str(raw["event_type"]),
        regime_weight=int(raw.get("regime_weight", 0)),
        keywords=list(raw.get("keywords", [])),
    )
