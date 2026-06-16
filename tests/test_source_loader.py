from step2quant.core.source_loader import load_sources_from_yaml


def test_load_sources_yaml(tmp_path):
    f = tmp_path / "sources.yaml"
    f.write_text("""
- slug: seeking_alpha
  name: Seeking Alpha
  adapter: rss
  url: https://seekingalpha.com/feed.xml
  enabled: true
  source_type: market_news
  region: US
  asset_scope: [us_equity]
  reliability_weight: 6
  legal_mode: metadata
  priority: 50
  poll_interval_minutes: 60

- slug: kirk
  name: Kirk
  adapter: html_list
  url: https://thekirkreport.com/
  params:
    item_selector: article.post
    title_selector: h2 a
    link_selector: h2 a@href
  enabled: false
""")
    defs = load_sources_from_yaml(f)
    assert len(defs) == 2
    assert defs[0].slug == "seeking_alpha"
    assert defs[0].adapter == "rss"
    assert defs[0].url == "https://seekingalpha.com/feed.xml"
    assert defs[0].enabled is True
    assert defs[0].source_type == "market_news"
    assert defs[0].region == "US"
    assert defs[0].asset_scope == ["us_equity"]
    assert defs[0].reliability_weight == 6
    assert defs[0].legal_mode == "metadata"
    assert defs[0].priority == 50
    assert defs[0].poll_interval_minutes == 60
    assert defs[1].params["item_selector"] == "article.post"
    assert defs[1].enabled is False
