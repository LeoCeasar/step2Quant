from datetime import UTC, datetime

from step2quant.adapters.rss import RssAdapter


def _load(fixtures_dir, name):
    return (fixtures_dir / name).read_bytes()


def test_rss_parses_two_items(fixtures_dir):
    body = _load(fixtures_dir, "rss_seeking_alpha.xml")
    items = list(RssAdapter("https://x").parse(body))
    assert len(items) == 2
    a = items[0]
    assert a.title == "Why I'm Bullish on TSLA"
    assert a.url == "https://seekingalpha.com/article/4691234"
    assert a.external_id == "sa-4691234"
    assert a.published_at == datetime(2026, 6, 1, 14, 30, tzinfo=UTC)
    assert a.raw_meta.get("author") == "John Doe"
    assert "Long Ideas" in a.raw_meta.get("categories", [])


def test_rss_empty(fixtures_dir):
    items = list(RssAdapter("u").parse(_load(fixtures_dir, "rss_empty.xml")))
    assert items == []


def test_rss_missing_pubdate(fixtures_dir):
    items = list(RssAdapter("u").parse(_load(fixtures_dir, "rss_no_pubdate.xml")))
    assert items[0].published_at is None


def test_rss_handles_cjk_and_emoji(fixtures_dir):
    items = list(RssAdapter("u").parse(_load(fixtures_dir, "rss_cjk_emoji.xml")))
    assert items[0].title == "中文标题 with emoji 🚀📈"


def test_rss_falls_back_to_link_when_no_guid():
    body = b"""<?xml version="1.0"?><rss><channel><item>
        <title>T</title><link>https://x.com/p/1</link>
        <pubDate>Mon, 01 Jun 2026 10:00:00 +0000</pubDate>
    </item></channel></rss>"""
    items = list(RssAdapter("u").parse(body))
    assert items[0].external_id == "https://x.com/p/1"
