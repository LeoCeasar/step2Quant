"""`step2quant-knowledge` CLI for taxonomy, cards, and Markdown-tree sync."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

import click
import yaml
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from step2quant.core.db import session_scope
from step2quant.knowledge import repository as repo
from step2quant.knowledge import service


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Return frontmatter metadata and body, preserving body content verbatim."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            meta = yaml.safe_load("".join(lines[1:i])) or {}
            return (meta if isinstance(meta, dict) else {}), "".join(lines[i + 1:])
    return {}, text


def import_tree(s: Session, root: Path) -> dict[str, int]:
    """Upsert a knowledge/<domain>/<topic>/<card>.md tree. Caller commits."""
    root = Path(root)
    summary = {
        "domains_created": 0,
        "domains_updated": 0,
        "topics_created": 0,
        "topics_updated": 0,
        "cards_created": 0,
        "cards_updated": 0,
    }

    for domain_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        dmeta = _read_sidecar(domain_dir / "_domain.yaml")
        domain, created = service.upsert_domain(
            s,
            name=str(dmeta.get("name", domain_dir.name)),
            slug=_meta_str(dmeta, "slug"),
            description=_meta_str(dmeta, "description"),
            sort_order=_meta_int(dmeta, "sort_order"),
        )
        s.flush()
        summary["domains_created" if created else "domains_updated"] += 1

        for topic_dir in sorted(p for p in domain_dir.iterdir() if p.is_dir()):
            tmeta = _read_sidecar(topic_dir / "_topic.yaml")
            topic, topic_created = service.upsert_topic(
                s,
                domain_id=domain.id,
                name=str(tmeta.get("name", topic_dir.name)),
                slug=_meta_str(tmeta, "slug"),
                description=_meta_str(tmeta, "description"),
                sort_order=_meta_int(tmeta, "sort_order"),
            )
            s.flush()
            summary["topics_created" if topic_created else "topics_updated"] += 1

            for card_file in sorted(topic_dir.glob("*.md")):
                if card_file.name.startswith("_"):
                    continue
                meta, body = parse_frontmatter(card_file.read_text(encoding="utf-8"))
                _, card_created = service.upsert_card(
                    s,
                    topic_id=topic.id,
                    title=_meta_str(meta, "title") or card_file.stem,
                    body_md=body,
                    slug=_meta_str(meta, "slug"),
                    card_type=_meta_str(meta, "card_type") or "basic",
                    structured=meta.get("structured") or {},
                    sort_order=_meta_int(meta, "sort_order"),
                )
                s.flush()
                summary["cards_created" if card_created else "cards_updated"] += 1
    return summary


def export_tree(s: Session, root: Path) -> int:
    """Export the current knowledge base as a Markdown tree."""
    count = 0
    root = Path(root)
    for domain in repo.list_domains(s):
        ddir = root / domain.slug
        ddir.mkdir(parents=True, exist_ok=True)
        _write_sidecar(
            ddir / "_domain.yaml",
            {
                "name": domain.name,
                "slug": domain.slug,
                "description": domain.description,
                "sort_order": domain.sort_order,
            },
        )
        for topic in repo.list_topics_for_domain(s, domain.id):
            tdir = ddir / topic.slug
            tdir.mkdir(parents=True, exist_ok=True)
            _write_sidecar(
                tdir / "_topic.yaml",
                {
                    "name": topic.name,
                    "slug": topic.slug,
                    "description": topic.description,
                    "sort_order": topic.sort_order,
                },
            )
            for card in repo.list_cards_for_topic(s, topic.id):
                meta = {
                    "title": card.title,
                    "slug": card.slug,
                    "card_type": card.card_type,
                    "structured": card.structured,
                    "sort_order": card.sort_order,
                }
                frontmatter = yaml.safe_dump(
                    _compact_meta(meta), allow_unicode=True, sort_keys=False
                ).strip()
                (tdir / f"{card.slug}.md").write_text(
                    f"---\n{frontmatter}\n---\n{card.body_md}", encoding="utf-8"
                )
                count += 1
    return count


def _read_sidecar(path: Path) -> dict:
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def _write_sidecar(path: Path, meta: dict) -> None:
    path.write_text(
        yaml.safe_dump(_compact_meta(meta), allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def _compact_meta(meta: dict) -> dict:
    return {k: v for k, v in meta.items() if v not in (None, {}, 0)}


def _meta_str(meta: dict, key: str) -> str | None:
    value = meta.get(key)
    return None if value is None else str(value)


def _meta_int(meta: dict, key: str) -> int:
    return int(meta.get(key, 0) or 0)


@click.group()
@click.option(
    "--db-url",
    envvar="STEP2QUANT_DB_URL",
    default=None,
    help="Postgres URL. Falls back to settings.db_url if unset.",
)
@click.pass_context
def main(ctx: click.Context, db_url: str | None) -> None:
    from step2quant.core.config import load_settings
    from step2quant.core.db import create_engine_from_url

    ctx.obj = create_engine_from_url(db_url or load_settings().db_url)


@main.command(name="import")
@click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.pass_obj
def import_cmd(engine: Engine, directory: Path) -> None:
    """Sync a Markdown tree into the DB."""
    with session_scope(engine) as s:
        summary = import_tree(s, directory)
    click.echo(json.dumps(summary, ensure_ascii=False))


@main.command(name="export")
@click.argument("directory", type=click.Path(file_okay=False, path_type=Path))
@click.pass_obj
def export_cmd(engine: Engine, directory: Path) -> None:
    """Write the DB knowledge base to a Markdown tree."""
    directory.mkdir(parents=True, exist_ok=True)
    with session_scope(engine) as s:
        count = export_tree(s, directory)
    click.echo(f"exported {count} cards to {directory}")


@main.group()
def domain() -> None:
    """Manage domains."""


@domain.command(name="add")
@click.option("--name", required=True)
@click.option("--slug", default=None)
@click.option("--description", default=None)
@click.option("--sort", "sort_order", default=0, type=int)
@click.pass_obj
def domain_add(
    engine: Engine, name: str, slug: str | None, description: str | None, sort_order: int
) -> None:
    with session_scope(engine) as s:
        domain = service.create_domain(
            s, name=name, slug=slug, description=description, sort_order=sort_order
        )
        s.flush()
        click.echo(domain.slug)


@domain.command(name="list")
@click.pass_obj
def domain_list(engine: Engine) -> None:
    with session_scope(engine) as s:
        for domain in repo.list_domains(s):
            click.echo(f"{domain.slug}\t{domain.name}")


@main.group()
def topic() -> None:
    """Manage topics."""


@topic.command(name="add")
@click.option("--domain", "domain_ref", required=True)
@click.option("--name", required=True)
@click.option("--slug", default=None)
@click.option("--description", default=None)
@click.option("--sort", "sort_order", default=0, type=int)
@click.pass_obj
def topic_add(
    engine: Engine,
    domain_ref: str,
    name: str,
    slug: str | None,
    description: str | None,
    sort_order: int,
) -> None:
    with session_scope(engine) as s:
        domain_obj = _resolve_domain(s, domain_ref)
        topic_obj = service.create_topic(
            s,
            domain_id=domain_obj.id,
            name=name,
            slug=slug,
            description=description,
            sort_order=sort_order,
        )
        s.flush()
        click.echo(f"{domain_obj.slug}/{topic_obj.slug}")


@topic.command(name="list")
@click.option("--domain", "domain_ref", default=None)
@click.pass_obj
def topic_list(engine: Engine, domain_ref: str | None) -> None:
    with session_scope(engine) as s:
        domains = [_resolve_domain(s, domain_ref)] if domain_ref else repo.list_domains(s)
        for domain_obj in domains:
            for topic_obj in repo.list_topics_for_domain(s, domain_obj.id):
                click.echo(f"{domain_obj.slug}/{topic_obj.slug}\t{topic_obj.name}")


@main.group()
def card() -> None:
    """Manage cards."""


@card.command(name="add")
@click.option(
    "--domain",
    "domain_ref",
    default=None,
    help="Optional domain slug/id for topic slug disambiguation.",
)
@click.option("--topic", "topic_ref", required=True)
@click.option("--title", required=True)
@click.option("--type", "card_type", default="basic")
@click.option("--body", default=None)
@click.option(
    "--body-file", type=click.Path(exists=True, dir_okay=False, path_type=Path), default=None
)
@click.option("--slug", default=None)
@click.option("--structured", default=None, help="JSON object")
@click.option("--sort", "sort_order", default=0, type=int)
@click.pass_obj
def card_add(
    engine: Engine,
    domain_ref: str | None,
    topic_ref: str,
    title: str,
    card_type: str,
    body: str | None,
    body_file: Path | None,
    slug: str | None,
    structured: str | None,
    sort_order: int,
) -> None:
    if body_file is not None:
        body = body_file.read_text(encoding="utf-8")
    if body is None:
        raise click.ClickException("provide --body or --body-file")
    structured_dict = json.loads(structured) if structured else {}
    if not isinstance(structured_dict, dict):
        raise click.ClickException("--structured must be a JSON object")
    with session_scope(engine) as s:
        topic_obj = _resolve_topic(s, domain_ref, topic_ref)
        card_obj = service.create_card(
            s,
            topic_id=topic_obj.id,
            title=title,
            body_md=body,
            slug=slug,
            card_type=card_type,
            structured=structured_dict,
            sort_order=sort_order,
        )
        s.flush()
        click.echo(card_obj.slug)


@card.command(name="list")
@click.option(
    "--domain",
    "domain_ref",
    default=None,
    help="Optional domain slug/id for topic slug disambiguation.",
)
@click.option("--topic", "topic_ref", default=None, help="Optional topic slug/id.")
@click.pass_obj
def card_list(engine: Engine, domain_ref: str | None, topic_ref: str | None) -> None:
    with session_scope(engine) as s:
        topics = (
            [_resolve_topic(s, domain_ref, topic_ref)]
            if topic_ref
            else _list_topics(s, domain_ref)
        )
        for topic_obj in topics:
            for card_obj in repo.list_cards_for_topic(s, topic_obj.id):
                click.echo(f"{card_obj.slug}\t[{card_obj.card_type}]\t{card_obj.title}")


@card.command(name="rm")
@click.option(
    "--domain", "domain_ref", default=None, help="Optional domain slug/id for slug lookup."
)
@click.option("--topic", "topic_ref", default=None, help="Optional topic slug/id for slug lookup.")
@click.argument("ref")
@click.pass_obj
def card_rm(engine: Engine, domain_ref: str | None, topic_ref: str | None, ref: str) -> None:
    with session_scope(engine) as s:
        card_obj = _resolve_card(s, ref, domain_ref=domain_ref, topic_ref=topic_ref)
        repo.delete_card(s, card_obj.id)
    click.echo(f"removed {ref}")


@main.group(name="type")
def type_group() -> None:
    """Manage card types."""


@type_group.command(name="add")
@click.option("--slug", required=True)
@click.option("--name", required=True)
@click.option("--description", default=None)
@click.option("--sort", "sort_order", default=0, type=int)
@click.pass_obj
def type_add(
    engine: Engine, slug: str, name: str, description: str | None, sort_order: int
) -> None:
    with session_scope(engine) as s:
        service.create_card_type(
            s, slug=slug, name=name, description=description, sort_order=sort_order
        )
    click.echo(slug)


@type_group.command(name="list")
@click.pass_obj
def type_list(engine: Engine) -> None:
    with session_scope(engine) as s:
        for card_type in repo.list_card_types(s):
            click.echo(f"{card_type.slug}\t{card_type.name}")


def _resolve_domain(s: Session, ref: str):
    domain_id = _uuid_or_none(ref)
    domain_obj = repo.get_domain(s, domain_id) if domain_id else repo.get_domain_by_slug(s, ref)
    if domain_obj is None:
        raise click.ClickException(f"domain not found: {ref}")
    return domain_obj


def _resolve_topic(s: Session, domain_ref: str | None, topic_ref: str):
    topic_id = _uuid_or_none(topic_ref)
    if topic_id is not None:
        topic_obj = repo.get_topic(s, topic_id)
        if topic_obj is None:
            raise click.ClickException(f"topic not found: {topic_ref}")
        return topic_obj

    candidates = [
        topic for topic in _list_topics(s, domain_ref)
        if topic.slug == topic_ref
    ]
    if len(candidates) > 1:
        raise click.ClickException(f"topic slug is ambiguous, provide --domain: {topic_ref}")
    topic_obj = candidates[0] if candidates else None
    if topic_obj is None:
        suffix = f" in domain {domain_ref}" if domain_ref else ""
        raise click.ClickException(f"topic not found{suffix}: {topic_ref}")
    return topic_obj


def _resolve_card(
    s: Session, ref: str, *, domain_ref: str | None = None, topic_ref: str | None = None
):
    card_id = _uuid_or_none(ref)
    if card_id is not None:
        card_obj = repo.get_card(s, card_id)
        if card_obj is None:
            raise click.ClickException(f"card not found: {ref}")
        return card_obj

    topics = (
        [_resolve_topic(s, domain_ref, topic_ref)]
        if topic_ref
        else _list_topics(s, domain_ref)
    )
    candidates = [
        card_obj
        for topic_obj in topics
        for card_obj in repo.list_cards_for_topic(s, topic_obj.id)
        if card_obj.slug == ref
    ]
    if len(candidates) > 1:
        raise click.ClickException(f"card slug is ambiguous, provide --topic: {ref}")
    if not candidates:
        raise click.ClickException(f"card not found: {ref}")
    return candidates[0]


def _list_topics(s: Session, domain_ref: str | None):
    domains = [_resolve_domain(s, domain_ref)] if domain_ref else repo.list_domains(s)
    return [
        topic_obj
        for domain_obj in domains
        for topic_obj in repo.list_topics_for_domain(s, domain_obj.id)
    ]


def _uuid_or_none(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None


if __name__ == "__main__":
    main()
