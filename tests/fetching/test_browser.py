import pytest


@pytest.mark.e2e
def test_browser_fetcher_loads_example():
    from step2quant.fetching.browser import BrowserFetcher
    bf = BrowserFetcher()
    try:
        html = bf.get("https://example.com/")
        assert "Example Domain" in html
    finally:
        bf.close()


def test_browser_fetcher_lazy_init():
    """Construction must not start chromium — important so plain unit runs are fast."""
    from step2quant.fetching.browser import BrowserFetcher
    bf = BrowserFetcher()
    assert bf._browser is None
    bf.close()  # close on uninitialized must be a no-op
