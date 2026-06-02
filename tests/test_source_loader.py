from step2quant.core.source_loader import load_sources_from_yaml


def test_load_sources_yaml(tmp_path):
    f = tmp_path / "sources.yaml"
    f.write_text("""
- slug: seeking_alpha
  name: Seeking Alpha
  adapter: rss
  url: https://seekingalpha.com/feed.xml
  enabled: true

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
    assert defs[1].params["item_selector"] == "article.post"
    assert defs[1].enabled is False
