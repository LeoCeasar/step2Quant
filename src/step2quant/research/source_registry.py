from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_RESEARCH_SOURCES_PATH = Path("config/research_sources.yaml")


@dataclass(frozen=True)
class SourceTypeSpec:
    key: str
    authority_rank: int
    description: str = ""


@dataclass(frozen=True)
class ProviderSpec:
    key: str
    source_types: tuple[str, ...]
    capabilities: tuple[str, ...]
    enabled: bool = True


@dataclass(frozen=True)
class ResearchSourceRegistry:
    source_type_specs: dict[str, SourceTypeSpec]
    provider_specs: tuple[ProviderSpec, ...]

    @property
    def source_types(self) -> set[str]:
        return set(self.source_type_specs)

    def validate_source_type(self, source_type: str) -> None:
        if source_type not in self.source_type_specs:
            raise ValueError(f"unknown research source type: {source_type}")

    def enabled_providers(
        self,
        *,
        capability: str | None = None,
        source_type: str | None = None,
    ) -> list[ProviderSpec]:
        if source_type is not None:
            self.validate_source_type(source_type)

        providers = [provider for provider in self.provider_specs if provider.enabled]
        if capability is not None:
            providers = [
                provider for provider in providers if capability in provider.capabilities
            ]
        if source_type is not None:
            providers = [
                provider for provider in providers if source_type in provider.source_types
            ]
        return providers


def load_source_registry(
    path: Path = DEFAULT_RESEARCH_SOURCES_PATH,
) -> ResearchSourceRegistry:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    source_type_specs = _load_source_type_specs(raw.get("source_types", []))
    provider_specs = _load_provider_specs(raw.get("providers", []), source_type_specs)
    return ResearchSourceRegistry(
        source_type_specs=source_type_specs,
        provider_specs=tuple(provider_specs),
    )


def _load_source_type_specs(raw_source_types: list[dict]) -> dict[str, SourceTypeSpec]:
    specs: dict[str, SourceTypeSpec] = {}
    for item in raw_source_types:
        key = str(item["key"])
        specs[key] = SourceTypeSpec(
            key=key,
            authority_rank=int(item.get("authority_rank", 0)),
            description=str(item.get("description", "")),
        )
    return specs


def _load_provider_specs(
    raw_providers: list[dict],
    source_type_specs: dict[str, SourceTypeSpec],
) -> list[ProviderSpec]:
    providers: list[ProviderSpec] = []
    for item in raw_providers:
        source_types = tuple(str(source_type) for source_type in item.get("source_types", []))
        for source_type in source_types:
            if source_type not in source_type_specs:
                raise ValueError(f"unknown research source type: {source_type}")

        providers.append(
            ProviderSpec(
                key=str(item["key"]),
                source_types=source_types,
                capabilities=tuple(str(capability) for capability in item.get("capabilities", [])),
                enabled=bool(item.get("enabled", True)),
            )
        )
    return providers
