#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import yaml

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.knowledge import repository as repo
from step2quant.knowledge.cli import import_tree


def main() -> None:
    parser = argparse.ArgumentParser(description="Materialize and import one knowledge card.")
    parser.add_argument("--domain", required=True)
    parser.add_argument("--topic", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--body-file", required=True, type=Path)
    parser.add_argument("--root", default=None, type=Path)
    parser.add_argument("--card-type", default="basic")
    parser.add_argument("--structured-json", default="{}")
    parser.add_argument("--sort-order", default=0, type=int)
    parser.add_argument("--slug", default=None)
    parser.add_argument("--db-url", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = args.root or Path(tempfile.mkdtemp(prefix="step2quant-kdcard-"))
    target = materialize_card(
        root=root,
        domain=args.domain,
        topic=args.topic,
        title=args.title,
        body_file=args.body_file,
        card_type=args.card_type,
        structured_json=args.structured_json,
        sort_order=args.sort_order,
        slug=args.slug,
    )

    print(f"created_file: {target}")
    if args.dry_run:
        print("dry_run: true")
        return

    engine = create_engine_from_url(args.db_url or load_settings().db_url)
    with session_scope(engine) as s:
        summary = import_tree(s, root)
    print(f"summary: {json.dumps(summary, ensure_ascii=False, separators=(',', ':'))}")

    with session_scope(engine) as s:
        card_line = find_card_line(s, args.domain, args.topic, args.title)
    if card_line is None:
        raise SystemExit("verification_failed: card not found after import")
    print(f"verified_card: {card_line}")


def materialize_card(
    *,
    root: Path,
    domain: str,
    topic: str,
    title: str,
    body_file: Path,
    card_type: str,
    structured_json: str,
    sort_order: int,
    slug: str | None,
) -> Path:
    structured = json.loads(structured_json)
    if not isinstance(structured, dict):
        raise SystemExit("--structured-json must decode to an object")

    meta = {
        "title": title,
        "card_type": card_type,
        "structured": structured,
        "sort_order": sort_order,
    }
    if slug:
        meta["slug"] = slug

    target = root / domain / topic / f"{title}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    frontmatter = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).strip()
    body = body_file.read_text(encoding="utf-8")
    target.write_text(f"---\n{frontmatter}\n---\n{body}", encoding="utf-8")
    return target


def find_card_line(s, domain_ref: str, topic_ref: str, title: str) -> str | None:
    for domain in repo.list_domains(s):
        if domain.name != domain_ref and domain.slug != domain_ref:
            continue
        for topic in repo.list_topics_for_domain(s, domain.id):
            if topic.name != topic_ref and topic.slug != topic_ref:
                continue
            for card in repo.list_cards_for_topic(s, topic.id):
                if card.title == title or card.slug == title:
                    return f"{card.slug}\t[{card.card_type}]\t{card.title}"
    return None


if __name__ == "__main__":
    main()
