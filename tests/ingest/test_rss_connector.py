from pathlib import Path

from step2quant.ingest.rss_connector import RssIngestConnector


class FakeFetcher:
    def get(self, url, state=None):
        return 200, {}, Path("tests/fixtures/rss_seeking_alpha.xml").read_bytes()


def test_rss_ingest_connector_emits_raw_items():
    connector = RssIngestConnector(fetcher=FakeFetcher())

    items = list(connector.fetch({"source_slug": "sa", "url": "https://example.com/rss"}))

    assert items
    assert items[0].source_slug == "sa"
    assert items[0].url
    assert items[0].title
