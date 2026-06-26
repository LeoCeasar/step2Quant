"""FastAPI app for the web console. Depends on core/ only; never imports pipeline/."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url
from step2quant.core.models import Article
from step2quant.knowledge import repository as repo
from step2quant.knowledge import service
from step2quant.knowledge.errors import ConflictError, NotFoundError, ValidationError
from step2quant.research import repository as research_repo
from step2quant.research.exporter import export_report
from step2quant.research.progress import compute_report_progress
from step2quant.web import repository as feed_repo
from step2quant.web.research_tasks import run_report_generation
from step2quant.web.schemas import (
    ArticleAnalysisOut,
    ArticleLinkCreate,
    ArticleOut,
    AssetEventOut,
    AssetLensOut,
    AssetSignalOut,
    BacktestOut,
    CardCreate,
    CardDetail,
    CardPage,
    CardSummary,
    CardTypeOut,
    CardUpdate,
    DomainCreate,
    DomainOut,
    EventAssetOut,
    EventCandidateEvidenceArticleOut,
    EventCandidateOut,
    EventTimelineGroup,
    MarketEventCreate,
    MarketEventOut,
    RelatedArticleOut,
    ResearchReportCreate,
    ResearchReportDetail,
    ResearchReportGenerate,
    ResearchReportSummary,
    SignalArticleOut,
    SignalClusterOut,
    SourceOut,
    StrategyLink,
    TopicCreate,
    TopicOut,
)

_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine_from_url(load_settings().db_url)
    return _engine


def get_session() -> Iterator[Session]:
    s = Session(_get_engine())
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_engine() -> Engine:
    # Overridable dependency so background generation uses the same engine as the
    # request (the test suite overrides this to point at the pytest database).
    return _get_engine()


knowledge = APIRouter(prefix="/api", tags=["knowledge"])


def _card_detail(s: Session, card_id: UUID) -> CardDetail:
    card = repo.get_card(s, card_id)
    if card is None:
        raise NotFoundError(f"card not found: {card_id}")
    articles = [ArticleOut.model_validate(a) for a in repo.list_article_links(s, card_id)]
    backtests: list[BacktestOut] = []
    if card.strategy_id is not None:
        backtests = [
            BacktestOut.model_validate(b)
            for b in repo.list_backtests_for_strategy(s, card.strategy_id)
        ]
    detail = CardDetail.model_validate(card)
    detail.linked_articles = articles
    detail.backtests = backtests
    return detail


@knowledge.get("/domains", response_model=list[DomainOut])
def list_domains(s: Session = Depends(get_session)):
    return repo.list_domains(s)


@knowledge.post("/domains", response_model=DomainOut, status_code=201)
def create_domain(payload: DomainCreate, s: Session = Depends(get_session)):
    domain = service.create_domain(
        s,
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        sort_order=payload.sort_order,
    )
    s.flush()
    return domain


@knowledge.delete("/domains/{domain_id}", status_code=204)
def delete_domain(domain_id: UUID, s: Session = Depends(get_session)):
    repo.delete_domain(s, domain_id)


@knowledge.get("/domains/{slug}/topics", response_model=list[TopicOut])
def topics_for_domain(slug: str, s: Session = Depends(get_session)):
    domain = repo.get_domain_by_slug(s, slug)
    if domain is None:
        raise HTTPException(status_code=404, detail="domain not found")
    return repo.list_topics_for_domain(s, domain.id)


@knowledge.get("/domains/{slug}/cards", response_model=list[CardSummary] | CardPage)
def cards_for_domain(
    slug: str,
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    s: Session = Depends(get_session),
):
    domain = repo.get_domain_by_slug(s, slug)
    if domain is None:
        raise HTTPException(status_code=404, detail="domain not found")
    if limit is None:
        return repo.list_cards_for_domain(s, domain.id)
    return CardPage(
        items=repo.list_cards_for_domain(s, domain.id, limit=limit, offset=offset),
        total=repo.count_cards_for_domain(s, domain.id),
        limit=limit,
        offset=offset,
    )


@knowledge.post("/topics", response_model=TopicOut, status_code=201)
def create_topic(payload: TopicCreate, s: Session = Depends(get_session)):
    topic = service.create_topic(
        s,
        domain_id=payload.domain_id,
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        sort_order=payload.sort_order,
    )
    s.flush()
    return topic


@knowledge.delete("/topics/{topic_id}", status_code=204)
def delete_topic(topic_id: UUID, s: Session = Depends(get_session)):
    repo.delete_topic(s, topic_id)


@knowledge.get("/topics/{topic_id}/cards", response_model=list[CardSummary] | CardPage)
def cards_for_topic(
    topic_id: UUID,
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    s: Session = Depends(get_session),
):
    if limit is None:
        return repo.list_cards_for_topic(s, topic_id)
    return CardPage(
        items=repo.list_cards_for_topic(s, topic_id, limit=limit, offset=offset),
        total=repo.count_cards_for_topic(s, topic_id),
        limit=limit,
        offset=offset,
    )


@knowledge.get("/cards", response_model=list[CardSummary] | CardPage)
def list_cards(
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    s: Session = Depends(get_session),
):
    if limit is None:
        return repo.list_cards_by_updated_at(s)
    return CardPage(
        items=repo.list_cards_by_updated_at(s, limit=limit, offset=offset),
        total=repo.count_cards(s),
        limit=limit,
        offset=offset,
    )


@knowledge.post("/cards", response_model=CardDetail, status_code=201)
def create_card(payload: CardCreate, s: Session = Depends(get_session)):
    card = service.create_card(
        s,
        topic_id=payload.topic_id,
        title=payload.title,
        body_md=payload.body_md,
        slug=payload.slug,
        card_type=payload.card_type,
        structured=payload.structured,
        sort_order=payload.sort_order,
    )
    s.flush()
    return _card_detail(s, card.id)


@knowledge.get("/cards/{card_id}", response_model=CardDetail)
def get_card(card_id: UUID, s: Session = Depends(get_session)):
    return _card_detail(s, card_id)


@knowledge.patch("/cards/{card_id}", response_model=CardDetail)
def update_card(card_id: UUID, payload: CardUpdate, s: Session = Depends(get_session)):
    service.update_card(s, card_id, fields=payload.model_dump(exclude_unset=True))
    s.flush()
    return _card_detail(s, card_id)


@knowledge.delete("/cards/{card_id}", status_code=204)
def delete_card(card_id: UUID, s: Session = Depends(get_session)):
    repo.delete_card(s, card_id)


@knowledge.post("/cards/{card_id}/articles", status_code=204)
def link_article(card_id: UUID, payload: ArticleLinkCreate, s: Session = Depends(get_session)):
    service.add_article_link(s, card_id, payload.article_id, payload.note)


@knowledge.delete("/cards/{card_id}/articles/{article_id}", status_code=204)
def unlink_article(card_id: UUID, article_id: UUID, s: Session = Depends(get_session)):
    repo.remove_article_link(s, card_id=card_id, article_id=article_id)


@knowledge.put("/cards/{card_id}/strategy", response_model=CardDetail)
def set_strategy(card_id: UUID, payload: StrategyLink, s: Session = Depends(get_session)):
    service.set_card_strategy(s, card_id, payload.strategy_id)
    s.flush()
    return _card_detail(s, card_id)


@knowledge.get("/search", response_model=list[CardSummary] | CardPage)
def search(
    q: str = Query(min_length=1),
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    s: Session = Depends(get_session),
):
    if limit is None:
        return repo.search_cards(s, q)
    return CardPage(
        items=repo.search_cards(s, q, limit=limit, offset=offset),
        total=repo.count_search_cards(s, q),
        limit=limit,
        offset=offset,
    )


@knowledge.get("/card-types", response_model=list[CardTypeOut])
def list_card_types(s: Session = Depends(get_session)):
    return repo.list_card_types(s)


feed = APIRouter(prefix="/api/feed", tags=["feed"])


@feed.get("/sources", response_model=list[SourceOut])
def feed_sources(s: Session = Depends(get_session)):
    return feed_repo.list_sources(s)


@feed.get("/articles", response_model=list[ArticleOut])
def feed_articles(
    date: date | None = None,
    source: str | None = None,
    q: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    s: Session = Depends(get_session),
):
    return feed_repo.list_articles(
        s, on_date=date, source_slug=source, q=q, limit=limit, offset=offset
    )


@feed.get("/articles/{article_id}", response_model=ArticleOut)
def feed_article(article_id: UUID, s: Session = Depends(get_session)):
    article = repo.get_article(s, article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="article not found")
    return article


research = APIRouter(prefix="/api/research", tags=["research"])


@research.get("/reports", response_model=list[ResearchReportSummary])
def list_research_reports(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    s: Session = Depends(get_session),
):
    return research_repo.list_reports(s, limit=limit, offset=offset)


@research.post("/reports", response_model=ResearchReportDetail, status_code=201)
def create_research_report(payload: ResearchReportCreate, s: Session = Depends(get_session)):
    report = research_repo.create_report(
        s,
        report_type=payload.report_type,
        subject_name=payload.subject_name,
        ticker=payload.ticker,
        market=payload.market,
        title=payload.title,
        brief=payload.brief,
    )
    s.flush()
    return research_repo.get_report(s, report.id)


@research.get("/reports/{report_id}", response_model=ResearchReportDetail)
def get_research_report(report_id: UUID, s: Session = Depends(get_session)):
    report = research_repo.get_report(s, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="research report not found")
    return report


@research.post("/reports/{report_id}/generate", response_model=ResearchReportDetail)
def generate_research_report(
    report_id: UUID,
    payload: ResearchReportGenerate,
    background_tasks: BackgroundTasks,
    s: Session = Depends(get_session),
    engine: Engine = Depends(get_engine),
):
    # Generation runs the real LLM across many agents (minutes), so kick it off in
    # the background and return immediately with status "generating". The client
    # polls GET /reports/{id}/status for progress and the finished report.
    report = research_repo.get_report(s, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="research report not found")
    report.status = "generating"
    report.error = None
    s.commit()
    background_tasks.add_task(
        run_report_generation, engine, report_id, payload.user_notes
    )
    return research_repo.get_report(s, report.id)


@research.get("/reports/{report_id}/status")
def get_research_report_status(report_id: UUID, s: Session = Depends(get_session)) -> dict:
    report = research_repo.get_report(s, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="research report not found")
    return compute_report_progress(report)


@research.post("/reports/{report_id}/exports/{format}", response_model=ResearchReportDetail)
def create_research_export(report_id: UUID, format: str, s: Session = Depends(get_session)):
    output_dir = Path("tmp/research_exports")
    try:
        export_report(s, report_id, format, output_dir=output_dir)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    s.flush()
    report = research_repo.get_report(s, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="research report not found")
    return report


@research.get("/reports/{report_id}/exports/{format}")
def download_research_export(report_id: UUID, format: str, s: Session = Depends(get_session)):
    report = research_repo.get_report(s, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="research report not found")
    export = next((item for item in report.exports if item.format == format), None)
    if export is None:
        raise HTTPException(status_code=404, detail="export not found")
    media_types = {
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    return FileResponse(
        export.file_path,
        filename=Path(export.file_path).name,
        media_type=media_types.get(format),
    )


signals = APIRouter(prefix="/api/signals", tags=["signals"])


def _signal_article_out(article, analyses: dict) -> SignalArticleOut | None:
    if article is None:
        return None
    analysis = analyses.get(article.id)
    return SignalArticleOut(
        id=article.id,
        source_id=article.source_id,
        source_slug=article.source.slug if article.source is not None else None,
        source_name=article.source.name if article.source is not None else None,
        title=article.title,
        url=article.url,
        published_at=article.published_at,
        analysis=ArticleAnalysisOut.model_validate(analysis) if analysis is not None else None,
    )


def _signal_cluster_out(s: Session, cluster) -> SignalClusterOut:
    related_articles = feed_repo.list_cluster_related_articles(
        s, cluster.id, cluster.representative_article_id
    )
    analysis_ids = [
        cluster.representative_article_id,
        *[article.id for article in related_articles],
    ]
    analyses = feed_repo.get_article_analyses(s, analysis_ids)
    representative = _signal_article_out(cluster.representative_article, analyses)
    related = [
        RelatedArticleOut(**signal_article.model_dump())
        for article in related_articles
        if (signal_article := _signal_article_out(article, analyses)) is not None
    ]
    return SignalClusterOut(
        id=cluster.id,
        title=cluster.title,
        summary_zh=cluster.summary_zh,
        category=cluster.category,
        asset_classes=cluster.asset_classes,
        tickers=cluster.tickers,
        final_signal_score=cluster.final_signal_score,
        article_count=cluster.article_count,
        source_count=cluster.source_count,
        first_seen_at=cluster.first_seen_at,
        last_seen_at=cluster.last_seen_at,
        representative_article=representative,
        related_articles=related,
        regime_candidate=bool(
            representative is not None
            and representative.analysis is not None
            and representative.analysis.regime_candidate
        ),
    )


@signals.get("", response_model=list[SignalClusterOut])
def list_signals(
    min_score: int | None = Query(default=None, ge=0, le=10),
    category: str | None = None,
    asset_class: str | None = None,
    ticker: str | None = None,
    regime_candidate: bool | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    s: Session = Depends(get_session),
):
    return [
        _signal_cluster_out(s, cluster)
        for cluster in feed_repo.list_signal_clusters(
            s,
            min_score=min_score,
            category=category,
            asset_class=asset_class,
            ticker=ticker,
            regime_candidate=regime_candidate,
            limit=limit,
            offset=offset,
        )
    ]


@signals.get("/{cluster_id}", response_model=SignalClusterOut)
def get_signal(cluster_id: UUID, s: Session = Depends(get_session)):
    cluster = feed_repo.get_signal_cluster(s, cluster_id)
    if cluster is None:
        raise HTTPException(status_code=404, detail="signal cluster not found")
    return _signal_cluster_out(s, cluster)


@signals.post("/{cluster_id}/event-candidate", response_model=EventCandidateOut, status_code=201)
def create_event_candidate_from_signal(cluster_id: UUID, s: Session = Depends(get_session)):
    candidate = feed_repo.create_event_candidate_from_cluster(s, cluster_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="signal cluster not found")
    s.flush()
    return _event_candidate_out(s, candidate)


event_candidates = APIRouter(prefix="/api/event-candidates", tags=["event-candidates"])


@event_candidates.get("", response_model=list[EventCandidateOut])
def list_event_candidates(status: str | None = None, s: Session = Depends(get_session)):
    return [
        _event_candidate_out(s, candidate)
        for candidate in feed_repo.list_event_candidates(s, status=status)
    ]


@event_candidates.post("/{candidate_id}/dismiss", response_model=EventCandidateOut)
def dismiss_event_candidate(candidate_id: UUID, s: Session = Depends(get_session)):
    candidate = feed_repo.dismiss_event_candidate(s, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="event candidate not found")
    s.flush()
    return _event_candidate_out(s, candidate)


@event_candidates.post("/{candidate_id}/confirm", response_model=MarketEventOut, status_code=201)
def confirm_event_candidate(candidate_id: UUID, s: Session = Depends(get_session)):
    result = feed_repo.confirm_event_candidate(s, candidate_id)
    if result is None:
        raise HTTPException(status_code=404, detail="event candidate not found")
    _candidate, event = result
    s.flush()
    return _event_out(event)


def _event_candidate_out(s: Session, candidate) -> EventCandidateOut:
    evidence_articles = []
    for article_id in candidate.evidence_article_ids:
        article = s.get(Article, article_id)
        if article is not None:
            evidence_articles.append(
                EventCandidateEvidenceArticleOut(
                    id=article.id,
                    title=article.title,
                    url=article.url,
                )
            )
    return EventCandidateOut(
        id=candidate.id,
        cluster_id=candidate.cluster_id,
        title=candidate.title,
        summary=candidate.summary,
        event_type=candidate.event_type,
        region=candidate.region,
        asset_classes=candidate.asset_classes,
        impact_direction=candidate.impact_direction,
        regime_score=candidate.regime_score,
        confidence=candidate.confidence,
        evidence_article_ids=candidate.evidence_article_ids,
        evidence_articles=evidence_articles,
        status=candidate.status,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
    )


events = APIRouter(prefix="/api/events", tags=["events"])


def _event_out(event) -> MarketEventOut:
    data = MarketEventOut.model_validate(event)
    data.window_days = feed_repo.event_window_days(event)
    data.assets = [asset for asset in event.assets]
    return data


def _period_key(event, bucket: str) -> tuple[date, str]:
    if bucket == "year":
        return date(event.event_date.year, 1, 1), f"{event.event_date.year}"
    if bucket == "week":
        start = event.event_date.fromisocalendar(
            event.event_date.isocalendar().year,
            event.event_date.isocalendar().week,
            1,
        )
        return start, f"{start.isoformat()} 周"
    return (
        date(event.event_date.year, event.event_date.month, 1),
        event.event_date.strftime("%Y-%m"),
    )


@events.post("", response_model=MarketEventOut, status_code=201)
def create_market_event(payload: MarketEventCreate, s: Session = Depends(get_session)):
    event = feed_repo.create_market_event(s, payload)
    s.flush()
    return _event_out(event)


@events.get("", response_model=list[MarketEventOut])
def list_market_events(
    asset_class: str | None = None,
    event_type: str | None = None,
    status: str | None = None,
    min_regime_score: int | None = Query(default=None, ge=0, le=5),
    short_window_only: bool = False,
    max_window_days: int = Query(default=7, ge=1, le=365),
    limit: int = Query(default=100, le=500),
    s: Session = Depends(get_session),
):
    return [
        _event_out(event)
        for event in feed_repo.list_market_events(
            s,
            asset_class=asset_class,
            event_type=event_type,
            status=status,
            min_regime_score=min_regime_score,
            short_window_only=short_window_only,
            max_window_days=max_window_days,
            limit=limit,
        )
    ]


@events.get("/timeline", response_model=list[EventTimelineGroup])
def event_timeline(
    bucket: str = Query(default="month", pattern="^(week|month|year)$"),
    asset_class: str | None = None,
    event_type: str | None = None,
    status: str | None = None,
    min_regime_score: int | None = Query(default=None, ge=0, le=5),
    short_window_only: bool = False,
    max_window_days: int = Query(default=7, ge=1, le=365),
    limit: int = Query(default=200, le=500),
    s: Session = Depends(get_session),
):
    rows = feed_repo.list_market_events(
        s,
        asset_class=asset_class,
        event_type=event_type,
        status=status,
        min_regime_score=min_regime_score,
        short_window_only=short_window_only,
        max_window_days=max_window_days,
        limit=limit,
    )
    groups: dict[date, dict] = {}
    for event in rows:
        period_start, label = _period_key(event, bucket)
        groups.setdefault(
            period_start,
            {"period_start": period_start, "period_label": label, "events": []},
        )
        groups[period_start]["events"].append(_event_out(event))
    for group in groups.values():
        group["events"].sort(key=lambda event: (event.event_date, event.created_at))
    return [EventTimelineGroup(**groups[key]) for key in sorted(groups)]


@events.get("/{event_id}", response_model=MarketEventOut)
def get_market_event(event_id: UUID, s: Session = Depends(get_session)):
    event = feed_repo.get_market_event(s, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="event not found")
    return _event_out(event)


assets = APIRouter(prefix="/api/assets", tags=["assets"])


@assets.get("/{symbol}", response_model=AssetLensOut)
def get_asset_lens(
    symbol: str,
    market: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    s: Session = Depends(get_session),
):
    normalized_symbol = symbol.upper()
    normalized_market = market.upper() if market else None
    signals = feed_repo.list_asset_signal_clusters(
        s,
        symbol=normalized_symbol,
        market=normalized_market,
        limit=limit,
    )
    events = feed_repo.list_asset_market_events(
        s,
        symbol=normalized_symbol,
        market=normalized_market,
        limit=limit,
    )
    return AssetLensOut(
        symbol=normalized_symbol,
        market=normalized_market,
        signals=[_asset_signal_out(s, cluster) for cluster in signals],
        events=[_asset_event_out(event) for event in events],
    )


def _asset_signal_out(s: Session, cluster) -> AssetSignalOut:
    signal = _signal_cluster_out(s, cluster)
    return AssetSignalOut(
        id=signal.id,
        title=signal.title,
        summary_zh=signal.summary_zh,
        category=signal.category,
        asset_classes=signal.asset_classes,
        tickers=signal.tickers,
        final_signal_score=signal.final_signal_score,
        article_count=signal.article_count,
        source_count=signal.source_count,
        last_seen_at=signal.last_seen_at,
        representative_article=signal.representative_article,
    )


def _asset_event_out(event) -> AssetEventOut:
    return AssetEventOut(
        id=event.id,
        event_date=event.event_date,
        title=event.title,
        summary=event.summary,
        event_type=event.event_type,
        asset_classes=event.asset_classes,
        regime_score=event.regime_score,
        status=event.status,
        source_urls=event.source_urls,
        assets=[EventAssetOut.model_validate(asset) for asset in event.assets],
    )


def create_app() -> FastAPI:
    app = FastAPI(title="step2Quant Console")

    @app.exception_handler(NotFoundError)
    def _notfound(_request, exc: NotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    def _conflict(_request, exc: ConflictError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(IntegrityError)
    def _integrity(_request, exc: IntegrityError):
        return JSONResponse(status_code=409, content={"detail": "integrity conflict"})

    @app.exception_handler(ValidationError)
    def _validation(_request, exc: ValidationError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    app.include_router(knowledge)
    app.include_router(feed)
    app.include_router(research)
    app.include_router(signals)
    app.include_router(event_candidates)
    app.include_router(events)
    app.include_router(assets)

    # Serve the built SPA when present (prod). Hashed assets are served directly;
    # any other non-/api path falls back to index.html so history-mode client routes
    # (/feed, /topics/:id, /cards/:id, ...) resolve on refresh and deep-link.
    dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    index = dist / "index.html"
    if dist.is_dir():
        if (dist / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=str(dist / "assets")), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str):
            # /api/* is handled by the routers above; anything still reaching here
            # under api/ is a genuine miss, not a client route.
            if full_path.startswith("api"):
                raise HTTPException(status_code=404, detail="not found")
            candidate = dist / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(index)

    return app


app = create_app()
