from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.core.models import Base, Source
from step2quant.pipeline.collector import sync_sources_from_yaml


def test_sync_creates_new_sources(postgresql, tmp_path):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)

    f = tmp_path / "s.yaml"
    f.write_text("""
- slug: a
  name: A
  adapter: rss
  url: http://a/
  enabled: true
- slug: b
  name: B
  adapter: ssrn
  enabled: false
""")
    sync_sources_from_yaml(engine, f)
    with session_scope(engine) as s:
        assert s.query(Source).count() == 2
        assert s.query(Source).filter_by(slug="b").one().enabled is False


def test_sync_updates_existing(postgresql, tmp_path):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    f = tmp_path / "s.yaml"
    f.write_text("- {slug: a, name: A1, adapter: rss, url: http://a/, enabled: true}\n")
    sync_sources_from_yaml(engine, f)
    f.write_text("- {slug: a, name: A2, adapter: rss, url: http://a-new/, enabled: false}\n")
    sync_sources_from_yaml(engine, f)
    with session_scope(engine) as s:
        a = s.query(Source).filter_by(slug="a").one()
        assert a.name == "A2"
        assert a.enabled is False
