from datetime import UTC, datetime

from step2quant.adapters.html_list import HtmlListAdapter


def test_parses_articles_with_dates(fixtures_dir):
    a = HtmlListAdapter(
        url="https://thekirkreport.com/",
        item_selector="article.post",
        title_selector="h2.entry-title a",
        link_selector="h2.entry-title a@href",
        date_selector="time.published@datetime",
    )
    items = list(a.parse((fixtures_dir / "html_kirk_report.html").read_bytes()))
    assert len(items) == 2
    assert items[0].title == "Post A"
    assert items[0].url == "https://thekirkreport.com/2026/06/01/post-a/"
    assert items[0].published_at == datetime(2026, 6, 1, 8, 0, tzinfo=UTC)


def test_resolves_relative_urls(fixtures_dir):
    a = HtmlListAdapter(
        url="https://thekirkreport.com/",
        item_selector="li.item",
        title_selector="a",
        link_selector="a@href",
    )
    items = list(a.parse((fixtures_dir / "html_relative_urls.html").read_bytes()))
    assert items[0].url == "https://thekirkreport.com/articles/abc"
    assert items[1].url == "https://thekirkreport.com/articles/def"


def test_external_id_falls_back_to_url(fixtures_dir):
    a = HtmlListAdapter(
        url="https://thekirkreport.com/",
        item_selector="article.post",
        title_selector="h2.entry-title a",
        link_selector="h2.entry-title a@href",
    )
    items = list(a.parse((fixtures_dir / "html_kirk_report.html").read_bytes()))
    assert items[0].external_id == items[0].url
