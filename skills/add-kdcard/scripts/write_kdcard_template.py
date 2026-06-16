#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def main() -> None:
    parser = argparse.ArgumentParser(description="Write a step2Quant knowledge-card markdown file.")
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--domain", required=True)
    parser.add_argument("--topic", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--body-file", required=True, type=Path)
    parser.add_argument("--card-type", default="basic")
    parser.add_argument("--structured-json", default="{}")
    parser.add_argument("--sort-order", default=0, type=int)
    parser.add_argument("--slug", default=None)
    args = parser.parse_args()

    structured = json.loads(args.structured_json)
    if not isinstance(structured, dict):
        raise SystemExit("--structured-json must decode to an object")

    meta = {
        "title": args.title,
        "card_type": args.card_type,
        "structured": structured,
        "sort_order": args.sort_order,
    }
    if args.slug:
        meta["slug"] = args.slug

    target = args.root / args.domain / args.topic / f"{args.title}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    frontmatter = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).strip()
    body = args.body_file.read_text(encoding="utf-8")
    target.write_text(f"---\n{frontmatter}\n---\n{body}", encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
