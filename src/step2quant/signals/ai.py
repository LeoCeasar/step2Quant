"""Structured AI analysis workflow for signal articles."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from step2quant.core.models import Article, ArticleAnalysis, ArticleAssetLink, Source
from step2quant.signals.prompts import (
    ARTICLE_ANALYSIS_INSTRUCTIONS,
    ARTICLE_ANALYSIS_PROMPT_VERSION,
)
from step2quant.signals.scoring import final_signal_score, score_article_heuristic


class AIAnalysisError(ValueError):
    pass


class AIClient(Protocol):
    def analyze_article(self, payload: dict) -> dict | str: ...


class OpenAIResponsesClient:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self._client = http_client or httpx.Client(timeout=timeout)

    def analyze_article(self, payload: dict) -> dict:
        response = self._client.post(
            f"{self.base_url}/responses",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "instructions": payload.get("instructions", ARTICLE_ANALYSIS_INSTRUCTIONS),
                "input": json.dumps(payload, ensure_ascii=False),
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "article_analysis",
                        "strict": True,
                        "schema": ARTICLE_ANALYSIS_JSON_SCHEMA,
                    }
                },
                "store": False,
            },
        )
        response.raise_for_status()
        try:
            response_data = response.json()
        except json.JSONDecodeError as exc:
            snippet = response.text[:200].strip() or "(empty response)"
            raise AIAnalysisError(
                f"AI provider response is not valid JSON: {snippet}"
            ) from exc
        return parse_article_analysis_response(_extract_response_text(response_data))


ARTICLE_ANALYSIS_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title_zh": {"type": "string"},
        "summary_zh": {"type": "string"},
        "category": {"type": "string"},
        "entities": {"type": "array", "items": {"type": "string"}},
        "tickers": {"type": "array", "items": {"type": "string"}},
        "asset_classes": {"type": "array", "items": {"type": "string"}},
        "asset_links": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "symbol": {"type": "string"},
                    "market": {"type": "string"},
                    "asset_class": {"type": "string"},
                    "relationship": {"type": "string"},
                    "direction_hint": {"type": "string"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": [
                    "symbol",
                    "market",
                    "asset_class",
                    "relationship",
                    "direction_hint",
                    "confidence",
                ],
            },
        },
        "score_breakdown": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "source_reliability_score": {"type": "integer", "minimum": 0, "maximum": 10},
                "market_sensitivity_score": {"type": "integer", "minimum": 0, "maximum": 10},
                "novelty_score": {"type": "integer", "minimum": 0, "maximum": 10},
                "persistence_score": {"type": "integer", "minimum": 0, "maximum": 10},
                "cross_source_confirmation_score": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10,
                },
                "asset_relevance_score": {"type": "integer", "minimum": 0, "maximum": 10},
                "timeliness_score": {"type": "integer", "minimum": 0, "maximum": 10},
            },
            "required": [
                "source_reliability_score",
                "market_sensitivity_score",
                "novelty_score",
                "persistence_score",
                "cross_source_confirmation_score",
                "asset_relevance_score",
                "timeliness_score",
            ],
        },
        "final_signal_score": {"type": "integer", "minimum": 0, "maximum": 10},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "reasoning_zh": {"type": "string"},
        "regime_candidate": {"type": "boolean"},
    },
    "required": [
        "title_zh",
        "summary_zh",
        "category",
        "entities",
        "tickers",
        "asset_classes",
        "score_breakdown",
        "final_signal_score",
        "confidence",
        "reasoning_zh",
        "regime_candidate",
    ],
}


def build_article_analysis_prompt(article: Article, source: Source, heuristic_score: int) -> dict:
    return {
        "instructions": ARTICLE_ANALYSIS_INSTRUCTIONS,
        "schema": {
            "title_zh": "string",
            "summary_zh": "string",
            "category": "string",
            "entities": "array",
            "tickers": "array",
            "asset_classes": "array",
            "asset_links": "array of article-linked assets",
            "score_breakdown": "object",
            "final_signal_score": "integer 0-10",
            "confidence": "low|medium|high",
            "reasoning_zh": "string",
            "regime_candidate": "boolean",
        },
        "heuristic_score": heuristic_score,
        "article": {
            "id": str(article.id),
            "title": article.title,
            "url": article.url,
            "published_at": article.published_at.isoformat() if article.published_at else None,
            "raw_meta": article.raw_meta,
        },
        "source": {
            "id": str(source.id),
            "slug": source.slug,
            "name": source.name,
            "adapter": source.adapter,
        },
    }


def parse_article_analysis_response(data: dict | str) -> dict:
    if isinstance(data, str):
        data = _parse_jsonish_response_text(data)
    if not isinstance(data, dict):
        raise AIAnalysisError("AI response must be a JSON object")

    required = {
        "title_zh",
        "summary_zh",
        "category",
        "entities",
        "tickers",
        "asset_classes",
        "score_breakdown",
        "final_signal_score",
        "confidence",
        "reasoning_zh",
        "regime_candidate",
    }
    missing = sorted(required - set(data))
    if missing:
        raise AIAnalysisError(f"AI response missing required fields: {', '.join(missing)}")

    data["final_signal_score"] = _clamp_score(data["final_signal_score"])
    data["asset_links"] = data.get("asset_links") or []
    return data


def _parse_jsonish_response_text(text: str) -> dict:
    candidates = [text.strip()]
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        candidates.append("\n".join(lines).strip())

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start >= 0 and end > start:
        candidates.append(stripped[start : end + 1])

    for candidate in candidates:
        if not candidate:
            continue
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
        raise AIAnalysisError("AI response must be a JSON object")

    snippet = stripped[:200] or "(empty response)"
    raise AIAnalysisError(f"AI response is not valid JSON: {snippet}")


def analyze_pending_articles(
    s: Session,
    client: AIClient,
    *,
    min_heuristic_score: int = 5,
    limit: int = 50,
    model: str | None = None,
    prompt_version: str = ARTICLE_ANALYSIS_PROMPT_VERSION,
) -> int:
    stmt = (
        select(Article, Source)
        .join(Source, Source.id == Article.source_id)
        .outerjoin(ArticleAnalysis, ArticleAnalysis.article_id == Article.id)
        .where(ArticleAnalysis.id.is_(None))
        .order_by(Article.published_at.desc().nullslast(), Article.fetched_at.desc())
        .limit(limit)
    )
    processed = 0
    for article, source in s.execute(stmt):
        heuristic_breakdown = score_article_heuristic(article, source)
        heuristic_score = final_signal_score(heuristic_breakdown)
        if heuristic_score < min_heuristic_score:
            continue
        payload = build_article_analysis_prompt(article, source, heuristic_score)
        parsed = parse_article_analysis_response(client.analyze_article(payload))
        s.add(
            ArticleAnalysis(
                article_id=article.id,
                language=parsed.get("language", "unknown"),
                title_zh=parsed["title_zh"],
                summary_zh=parsed["summary_zh"],
                category=parsed["category"],
                entities=parsed["entities"],
                tickers=[ticker.upper() for ticker in parsed["tickers"]],
                asset_classes=parsed["asset_classes"],
                source_reliability_score=int(
                    parsed["score_breakdown"].get(
                        "source_reliability_score",
                        heuristic_breakdown.source_reliability_score,
                    )
                ),
                market_sensitivity_score=int(
                    parsed["score_breakdown"].get(
                        "market_sensitivity_score",
                        heuristic_breakdown.market_sensitivity_score,
                    )
                ),
                novelty_score=int(
                    parsed["score_breakdown"].get(
                        "novelty_score",
                        heuristic_breakdown.novelty_score,
                    )
                ),
                persistence_score=int(
                    parsed["score_breakdown"].get(
                        "persistence_score",
                        heuristic_breakdown.persistence_score,
                    )
                ),
                cross_source_confirmation_score=int(
                    parsed["score_breakdown"].get(
                        "cross_source_confirmation_score",
                        heuristic_breakdown.cross_source_confirmation_score,
                    )
                ),
                asset_relevance_score=int(
                    parsed["score_breakdown"].get(
                        "asset_relevance_score",
                        heuristic_breakdown.asset_relevance_score,
                    )
                ),
                timeliness_score=int(
                    parsed["score_breakdown"].get(
                        "timeliness_score",
                        heuristic_breakdown.timeliness_score,
                    )
                ),
                final_signal_score=parsed["final_signal_score"],
                confidence=parsed["confidence"],
                reasoning_zh=parsed["reasoning_zh"],
                score_breakdown=parsed["score_breakdown"],
                regime_candidate=bool(parsed["regime_candidate"]),
                ai_model=model or getattr(client, "model", None),
                prompt_version=prompt_version,
            )
        )
        _persist_article_asset_links(s, article, parsed["asset_links"])
        article.ai_processed_at = datetime.now(UTC)
        processed += 1
    return processed


def _persist_article_asset_links(s: Session, article: Article, asset_links: list[dict]) -> None:
    for link in asset_links:
        symbol = str(link.get("symbol", "")).strip().upper()
        market = str(link.get("market", "")).strip().upper()
        if not symbol or not market:
            continue
        s.add(
            ArticleAssetLink(
                article_id=article.id,
                symbol=symbol,
                market=market,
                asset_class=link.get("asset_class"),
                relationship=link.get("relationship"),
                direction_hint=link.get("direction_hint"),
                confidence=link.get("confidence"),
                source="ai",
            )
        )


def _clamp_score(value) -> int:
    try:
        score = int(value)
    except (TypeError, ValueError) as exc:
        raise AIAnalysisError("final_signal_score must be an integer") from exc
    return max(0, min(10, score))


def _extract_response_text(data: dict) -> str:
    for item in data.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text" and "text" in content:
                return content["text"]
    if "output_text" in data:
        return data["output_text"]
    raise AIAnalysisError("OpenAI response did not include output text")
