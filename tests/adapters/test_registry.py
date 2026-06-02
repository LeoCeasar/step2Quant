from step2quant.adapters import REGISTRY, build_adapter


def test_registry_contains_all_four():
    assert set(REGISTRY.keys()) == {"rss", "html_list", "ssrn", "playwright_html"}


def test_build_html_list_adapter():
    a = build_adapter(
        "html_list",
        url="https://x.com/",
        item_selector="li",
        title_selector="a",
        link_selector="a@href",
    )
    assert a.name == "html_list"
    assert a.url == "https://x.com/"


def test_build_unknown_raises():
    import pytest
    with pytest.raises(KeyError):
        build_adapter("nope")
