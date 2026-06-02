from datetime import UTC, datetime

from step2quant.adapters.ssrn import SsrnAdapter


def test_ssrn_parses_papers(fixtures_dir):
    body = (fixtures_dir / "ssrn_finance.json").read_bytes()
    items = list(SsrnAdapter(network_id=203).parse(body))
    assert len(items) == 2
    assert items[0].external_id == "ssrn-4123456"
    assert items[0].title == "On the Cross-Section of Returns"
    assert items[0].url == "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4123456"
    assert items[0].published_at == datetime(2026, 5, 30, tzinfo=UTC)
    assert items[0].raw_meta["authors"] == ["Eugene Fama"]
    assert items[0].raw_meta["abstract"].startswith("We study")
