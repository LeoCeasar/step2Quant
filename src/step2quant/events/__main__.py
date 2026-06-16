from __future__ import annotations

import click

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.events.seed import seed_structural_market_events


@click.group()
def main() -> None:
    """Manage curated market-structure events."""


@main.command("seed")
def seed() -> None:
    """Insert curated crypto and digital-asset structural events."""
    settings = load_settings()
    engine = create_engine_from_url(settings.db_url)
    with session_scope(engine) as s:
        inserted = seed_structural_market_events(s)
    click.echo(f"inserted {inserted} structural market events")


if __name__ == "__main__":
    main()
