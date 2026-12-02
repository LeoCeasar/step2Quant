from __future__ import annotations

from uuid import UUID

import click
from sqlalchemy.orm import Session

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url
from step2quant.research.generator import generate_report
from step2quant.research.repository import create_report


def _session() -> Session:
    engine = create_engine_from_url(load_settings().db_url)
    return Session(engine)


@click.group()
def main() -> None:
    """Research workbench commands."""


@main.command()
@click.option("--subject", "subject_name", required=True)
@click.option("--ticker", default=None)
@click.option("--market", default=None)
def create(subject_name: str, ticker: str | None, market: str | None) -> None:
    """Create a draft research report."""
    with _session() as s:
        report = create_report(
            s,
            report_type="company_deep_dive",
            subject_name=subject_name,
            ticker=ticker,
            market=market,
            title=None,
            brief={},
        )
        s.commit()
        click.echo(str(report.id))


@main.command()
@click.argument("report_id")
def generate(report_id: str) -> None:
    """Generate a research report."""
    with _session() as s:
        report = generate_report(s, UUID(report_id), user_notes=None)
        s.commit()
        click.echo(report.status)
