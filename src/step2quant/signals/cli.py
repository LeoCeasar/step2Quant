from __future__ import annotations

from datetime import UTC, datetime

import click
from sqlalchemy import func, select

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.core.models import Article, ArticleAnalysis, PipelineRun, Source
from step2quant.signals.aggregation import auto_create_event_candidates, rebuild_clusters
from step2quant.signals.ai import OpenAIResponsesClient, analyze_pending_articles
from step2quant.signals.scoring import score_pending_articles
from step2quant.signals.summary import summarize_pending_articles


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


@main.command("summarize-pending")
@click.option("--limit", default=100, show_default=True, type=int)
@click.option("--max-age-days", default=7, show_default=True, type=int)
def summarize_pending(limit: int, max_age_days: int) -> None:
    settings = load_settings()
    client = _configured_ai_client(settings)
    engine = create_engine_from_url(settings.db_url)
    with session_scope(engine) as s:
        count = summarize_pending_articles(
            s,
            client,
            limit=limit,
            max_age_days=max_age_days,
        )
    click.echo(f"summarized {count} articles")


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
    failure: Exception | None = None
    with session_scope(engine) as s:
        run = PipelineRun(
            run_type="signals",
            status="running",
            scored_count=0,
            analyzed_count=0,
            cluster_count=0,
            started_at=datetime.now(UTC),
        )
        s.add(run)
        s.flush()
        try:
            scored = score_pending_articles(s, limit=limit)
            analyzed = analyze_pending_articles(
                s,
                client,
                min_heuristic_score=settings.ai.min_heuristic_score,
                limit=limit,
                model=settings.ai.model or None,
            )
            clusters = rebuild_clusters(s)
            candidates = auto_create_event_candidates(s)
            run.status = "success"
            run.scored_count = scored
            run.analyzed_count = analyzed
            run.cluster_count = clusters
        except Exception as exc:  # pragma: no cover - exercised via Click integration tests later.
            failure = exc
            run.status = "failed"
            run.error = str(exc)
            scored = run.scored_count
            analyzed = run.analyzed_count
            clusters = run.cluster_count
            candidates = 0
        finally:
            run.finished_at = datetime.now(UTC)
    if failure is not None:
        raise click.ClickException(str(failure))
    click.echo(
        f"scored {scored}, analyzed {analyzed}, "
        f"created {clusters} clusters, {candidates} candidates"
    )


@main.command("doctor")
@click.option("--live", is_flag=True, help="Check database-backed runtime status.")
def doctor(live: bool) -> None:
    settings = load_settings()
    _validate_ai_settings(settings)
    click.echo(f"AI enabled: {'yes' if settings.ai.enabled else 'no'}")
    click.echo(f"model: {settings.ai.model or '(unset)'}")
    click.echo(f"base_url: {settings.ai.base_url or 'https://api.openai.com/v1'}")
    click.echo(f"api_style: {settings.ai.api_style}")
    click.echo(f"min_heuristic_score: {settings.ai.min_heuristic_score}")
    click.echo(f"max_articles_per_run: {settings.ai.max_articles_per_run}")
    if not live:
        return

    try:
        engine = create_engine_from_url(settings.db_url)
        with session_scope(engine) as s:
            status = _live_runtime_status(s)
    except Exception as exc:
        raise click.ClickException(f"DB status: failed ({exc})") from exc

    latest_run = status["latest_pipeline_run"]
    click.echo("DB status: ok")
    click.echo(f"source count: {status['source_count']}")
    click.echo(f"pending article count: {status['pending_article_count']}")
    if latest_run is None:
        click.echo("latest pipeline run: none")
    else:
        click.echo(
            "latest pipeline run: "
            f"{latest_run['status']} "
            f"(scored {latest_run['scored_count']}, "
            f"analyzed {latest_run['analyzed_count']}, "
            f"clusters {latest_run['cluster_count']})"
        )


def _live_runtime_status(s) -> dict:
    source_count = s.scalar(select(func.count(Source.id))) or 0
    pending_article_count = (
        s.scalar(
            select(func.count(Article.id))
            .outerjoin(ArticleAnalysis, ArticleAnalysis.article_id == Article.id)
            .where(ArticleAnalysis.id.is_(None))
        )
        or 0
    )
    latest_pipeline_run = s.scalars(
        select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(1)
    ).first()
    latest_pipeline_run_out = None
    if latest_pipeline_run is not None:
        latest_pipeline_run_out = {
            "status": latest_pipeline_run.status,
            "scored_count": latest_pipeline_run.scored_count,
            "analyzed_count": latest_pipeline_run.analyzed_count,
            "cluster_count": latest_pipeline_run.cluster_count,
        }
    return {
        "source_count": source_count,
        "pending_article_count": pending_article_count,
        "latest_pipeline_run": latest_pipeline_run_out,
    }


def _configured_ai_client(settings):
    _validate_ai_settings(settings)
    return OpenAIResponsesClient(
        api_key=settings.ai.api_key,
        model=settings.ai.model,
        base_url=settings.ai.base_url or "https://api.openai.com/v1",
        api_style=settings.ai.api_style,
    )


def _validate_ai_settings(settings) -> None:
    if not settings.ai.enabled:
        raise click.ClickException("AI analysis is disabled; set STEP2QUANT_AI_ENABLED=true")
    if not settings.ai.api_key:
        raise click.ClickException("STEP2QUANT_OPENAI_API_KEY is required for AI analysis")
    if not settings.ai.model:
        raise click.ClickException("STEP2QUANT_AI_MODEL is required for AI analysis")
    if settings.ai.api_style not in {"responses", "chat_completions"}:
        raise click.ClickException(
            "STEP2QUANT_AI_API_STYLE must be 'responses' or 'chat_completions'"
        )


if __name__ == "__main__":
    main()
