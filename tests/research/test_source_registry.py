import pytest

from step2quant.research.source_registry import load_source_registry


def test_load_default_registry_returns_required_source_types():
    registry = load_source_registry()

    assert {
        "official_filing",
        "investor_relations",
        "financial_data",
        "news_search",
        "sentiment_news",
        "analyst_headline",
        "local_context",
    }.issubset(registry.source_types)


def test_unknown_source_type_raises_validation_error():
    registry = load_source_registry()

    with pytest.raises(ValueError, match="unknown research source type"):
        registry.validate_source_type("message_board")


def test_disabled_provider_is_not_selected_for_a_run(tmp_path):
    config = tmp_path / "research_sources.yaml"
    config.write_text(
        """
source_types:
  - key: news_search
    authority_rank: 40
providers:
  - key: active_search
    source_types: [news_search]
    capabilities: [web_search]
    enabled: true
  - key: disabled_search
    source_types: [news_search]
    capabilities: [web_search]
    enabled: false
""",
        encoding="utf-8",
    )
    registry = load_source_registry(config)

    assert [provider.key for provider in registry.enabled_providers()] == ["active_search"]


def test_sentiment_providers_are_discoverable_separately_from_financial_data():
    registry = load_source_registry()

    sentiment = registry.enabled_providers(capability="sentiment")
    financial = registry.enabled_providers(capability="financial_data")

    assert sentiment
    assert financial
    assert {provider.key for provider in sentiment}.isdisjoint(
        {provider.key for provider in financial}
    )
