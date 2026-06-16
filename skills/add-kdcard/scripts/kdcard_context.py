#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.knowledge import repository as repo


def main() -> None:
    parser = argparse.ArgumentParser(description="Print compact knowledge taxonomy context.")
    parser.add_argument("--db-url", default=None)
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args()

    engine = create_engine_from_url(args.db_url or load_settings().db_url)
    with session_scope(engine) as s:
        domains = repo.list_domains(s)
        payload = {
            "domains": [domain.name for domain in domains],
            "topics": {
                domain.name: [
                    topic.name for topic in repo.list_topics_for_domain(s, domain.id)
                ]
                for domain in domains
            },
            "types": [card_type.slug for card_type in repo.list_card_types(s)],
        }

    print(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2 if args.pretty else None,
            separators=None if args.pretty else (",", ":"),
        )
    )


if __name__ == "__main__":
    main()
