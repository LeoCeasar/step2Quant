from .base import NeedsBrowser, RateLimited, RawArticle, SourceAdapter, SourceState
from .html_list import HtmlListAdapter
from .playwright_html import PlaywrightHtmlAdapter
from .rss import RssAdapter
from .ssrn import SsrnAdapter

REGISTRY: dict[str, type] = {
    "rss": RssAdapter,
    "html_list": HtmlListAdapter,
    "ssrn": SsrnAdapter,
    "playwright_html": PlaywrightHtmlAdapter,
}


def build_adapter(name: str, **params):
    if name not in REGISTRY:
        raise KeyError(f"unknown adapter: {name}")
    return REGISTRY[name](**params)


__all__ = [
    "RawArticle", "SourceState", "SourceAdapter", "NeedsBrowser", "RateLimited",
    "RssAdapter", "HtmlListAdapter", "SsrnAdapter", "PlaywrightHtmlAdapter",
    "REGISTRY", "build_adapter",
]
