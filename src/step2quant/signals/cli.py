from __future__ import annotations

import click

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.signals.aggregation import rebuild_clusters
from step2quant.signals.ai import OpenAIResponsesClient, analyze_pending_articles
from step2quant.signals.scoring import score_pending_articles


@click.group()
def main() -> None:
    """Process signal scores, AI analyses, and news clusters."""


@main.command("score-pending")
@click.option("--limit", default=100, show_default=True, type=int)
def score_pending(limit: int) -> None:
    settings = load_settings()
    engine = create_engine_from_url(settings.db_url)
    with session_scope(engine) as s:
        count = score_pending_articles(s, limit=limit)
    click.echo(f"scored {count} pending articles")


@main.command("analyze-pending")
@click.option("--limit", default=50, show_default=True, type=int)
def analyze_pending(limit: int) -> None:
    settings = load_settings()
    client = _configured_ai_client(settings)
    engine = create_engine_from_url(settings.db_url)
    with session_scope(engine) as s:
        count = analyze_pending_articles(
            s,
            client,
            min_heuristic_score=settings.ai.min_heuristic_score,
            limit=limit,
            model=settings.ai.model or None,
        )
    click.echo(f"analyzed {count} pending articles")


@main.command("rebuild-clusters")
@click.option("--since", "since_date", type=click.DateTime(formats=["%Y-%m-%d"]), default=None)
def rebuild_signal_clusters(since_date) -> None:
    settings = load_settings()
    engine = create_engine_from_url(settings.db_url)
    with session_scope(engine) as s:
        count = rebuild_clusters(s, since=since_date)
    click.echo(f"created {count} signal clusters")


@main.command("run-pipeline")
@click.option("--limit", default=50, show_default=True, type=int)
def run_pipeline(limit: int) -> None:
    settings = load_settings()
    client = _configured_ai_client(settings)
    engine = create_engine_from_url(settings.db_url)
    with session_scope(engine) as s:
        scored = score_pending_articles(s, limit=limit)
        analyzed = analyze_pending_articles(
            s,
            client,
            min_heuristic_score=settings.ai.min_heuristic_score,
            limit=limit,
            model=settings.ai.model or None,
        )
        clusters = rebuild_clusters(s)
    click.echo(f"scored {scored}, analyzed {analyzed}, created {clusters} clusters")


def _configured_ai_client(settings):
    if not settings.ai.enabled:
        raise click.ClickException("AI analysis is disabled; set ai.enabled=true first")
    if not settings.ai.api_key:
        raise click.ClickException("STEP2QUANT_OPENAI_API_KEY is required for AI analysis")
    if not settings.ai.model:
        raise click.ClickException("ai.model is required for AI analysis")
    return OpenAIResponsesClient(
        api_key=settings.ai.api_key,
        model=settings.ai.model,
        base_url=settings.ai.base_url or "https://api.openai.com/v1",
    )


if __name__ == "__main__":
    main()
