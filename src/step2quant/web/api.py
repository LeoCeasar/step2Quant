"""FastAPI app for the web console. Depends on core/ only; never imports pipeline/."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url
from step2quant.web import repository as repo
from step2quant.web import service
from step2quant.web.errors import ConflictError, NotFoundError
from step2quant.web.schemas import (
    ArticleLinkCreate,
    ArticleOut,
    CardCreate,
    CardDetail,
    CardSummary,
    CardUpdate,
    DomainCreate,
    DomainOut,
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


knowledge = APIRouter(prefix="/api", tags=["knowledge"])


@knowledge.get("/domains", response_model=list[DomainOut])
def list_domains(s: Session = Depends(get_session)):
    return repo.list_domains(s)


@knowledge.post("/domains", response_model=DomainOut, status_code=201)
def create_domain(payload: DomainCreate, s: Session = Depends(get_session)):
    domain = service.create_domain(s, payload)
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


@knowledge.post("/topics", response_model=TopicOut, status_code=201)
def create_topic(payload: TopicCreate, s: Session = Depends(get_session)):
    topic = service.create_topic(s, payload)
    s.flush()
    return topic


@knowledge.delete("/topics/{topic_id}", status_code=204)
def delete_topic(topic_id: UUID, s: Session = Depends(get_session)):
    repo.delete_topic(s, topic_id)


@knowledge.get("/topics/{topic_id}/cards", response_model=list[CardSummary])
def cards_for_topic(topic_id: UUID, s: Session = Depends(get_session)):
    return repo.list_cards_for_topic(s, topic_id)


@knowledge.post("/cards", response_model=CardDetail, status_code=201)
def create_card(payload: CardCreate, s: Session = Depends(get_session)):
    card = service.create_card(s, payload)
    s.flush()
    return service.get_card_detail(s, card.id)


@knowledge.get("/cards/{card_id}", response_model=CardDetail)
def get_card(card_id: UUID, s: Session = Depends(get_session)):
    return service.get_card_detail(s, card_id)


@knowledge.patch("/cards/{card_id}", response_model=CardDetail)
def update_card(card_id: UUID, payload: CardUpdate, s: Session = Depends(get_session)):
    service.update_card(s, card_id, payload)
    s.flush()
    return service.get_card_detail(s, card_id)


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
    return service.get_card_detail(s, card_id)


@knowledge.get("/search", response_model=list[CardSummary])
def search(q: str = Query(min_length=1), s: Session = Depends(get_session)):
    return repo.search_cards(s, q)


feed = APIRouter(prefix="/api/feed", tags=["feed"])


@feed.get("/sources", response_model=list[SourceOut])
def feed_sources(s: Session = Depends(get_session)):
    return repo.list_sources(s)


@feed.get("/articles", response_model=list[ArticleOut])
def feed_articles(
    date: date | None = None,
    source: str | None = None,
    q: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    s: Session = Depends(get_session),
):
    return repo.list_articles(s, on_date=date, source_slug=source, q=q, limit=limit, offset=offset)


@feed.get("/articles/{article_id}", response_model=ArticleOut)
def feed_article(article_id: UUID, s: Session = Depends(get_session)):
    article = repo.get_article(s, article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="article not found")
    return article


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

    app.include_router(knowledge)
    app.include_router(feed)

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
