from pathlib import Path

import pytest

from step2quant.knowledge import repository as repo
from step2quant.knowledge.cli import (
    _resolve_card,
    _resolve_topic,
    export_tree,
    import_tree,
    parse_frontmatter,
)
from step2quant.knowledge.errors import ValidationError


def test_parse_frontmatter_preserves_body_with_dashes():
    text = "---\ntitle: T\ncard_type: basic\n---\n# Heading\n\nbody\n\n---\n\nmore\n"
    meta, body = parse_frontmatter(text)
    assert meta == {"title": "T", "card_type": "basic"}
    assert body == "# Heading\n\nbody\n\n---\n\nmore\n"


def test_parse_frontmatter_absent():
    text = "# no frontmatter\n"
    meta, body = parse_frontmatter(text)
    assert meta == {}
    assert body == text


def test_import_tree_creates_then_idempotent(session, tmp_path):
    _write_tree(tmp_path)
    summary1 = import_tree(session, tmp_path)
    session.flush()
    assert summary1["cards_created"] == 1
    domains = repo.list_domains(session)
    assert [d.slug for d in domains] == ["量化基础"]
    topic = repo.list_topics_for_domain(session, domains[0].id)[0]
    card = repo.list_cards_for_topic(session, topic.id)[0]
    assert card.title == "动量因子"
    assert card.body_md == "# 动量因子\n正文\n"

    summary2 = import_tree(session, tmp_path)
    session.flush()
    assert summary2["cards_created"] == 0
    assert summary2["cards_updated"] == 1
    assert len(repo.list_cards_for_topic(session, topic.id)) == 1


def test_import_tree_unknown_type_raises(session, tmp_path):
    card = tmp_path / "d" / "t" / "c.md"
    card.parent.mkdir(parents=True)
    card.write_text("---\ntitle: C\ncard_type: nope\n---\nbody\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        import_tree(session, tmp_path)


def test_cli_resolvers_accept_slug_and_uuid(session):
    domain = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    topic = repo.create_topic(
        session, domain_id=domain.id, slug="t", name="T", description=None, sort_order=0
    )
    session.flush()
    card = repo.create_card(
        session,
        topic_id=topic.id,
        slug="c",
        title="C",
        body_md="body",
        card_type="basic",
        structured={},
        sort_order=0,
    )
    session.flush()

    assert _resolve_topic(session, None, "t").id == topic.id
    assert _resolve_topic(session, None, str(topic.id)).id == topic.id
    assert _resolve_card(session, "c").id == card.id
    assert _resolve_card(session, str(card.id)).id == card.id


def test_export_tree_round_trips_import_shape(session, tmp_path):
    _write_tree(tmp_path)
    import_tree(session, tmp_path)
    session.flush()

    out = tmp_path / "out"
    count = export_tree(session, out)
    assert count == 1
    exported = out / "量化基础" / "因子模型" / "动量因子.md"
    assert exported.exists()
    assert "# 动量因子\n正文\n" in exported.read_text(encoding="utf-8")


def _write_tree(root: Path) -> None:
    card = root / "量化基础" / "因子模型" / "动量因子.md"
    card.parent.mkdir(parents=True)
    card.write_text(
        "---\ntitle: 动量因子\ncard_type: basic\n---\n# 动量因子\n正文\n", encoding="utf-8"
    )
