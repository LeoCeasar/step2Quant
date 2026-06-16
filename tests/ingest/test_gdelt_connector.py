from step2quant.ingest.gdelt_connector import GdeltIngestConnector


class FakeFetcher:
    def __init__(self):
        self.urls = []

    def get(self, url, state=None):
        self.urls.append(url)
        return (
            200,
            {},
            b"""
            {
              "articles": [
                {
                  "title": "Fed and Bitcoin market reaction",
                  "url": "https://example.com/fed-bitcoin",
                  "domain": "example.com",
                  "seendate": "20240110123000"
                }
              ]
            }
            """,
        )


def test_gdelt_connector_emits_raw_items_with_domain_and_timestamp():
    fetcher = FakeFetcher()
    connector = GdeltIngestConnector(fetcher=fetcher)

    items = list(connector.fetch({"source_slug": "gdelt_market_news"}))

    assert items[0].title == "Fed and Bitcoin market reaction"
    assert items[0].url == "https://example.com/fed-bitcoin"
    assert items[0].raw_meta["source_domain"] == "example.com"
    assert items[0].published_at.isoformat() == "2024-01-10T12:30:00+00:00"
    assert "query=" in fetcher.urls[0]
