from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol

from step2quant.research.agents import ResearchAgentSpec
from step2quant.research.prompts import build_agent_prompt


class ResearchAIClient(Protocol):
    def run_agent(
        self,
        *,
        agent: ResearchAgentSpec,
        report_context: dict,
        evidence_context: list[dict],
        upstream_outputs: dict[str, dict],
    ) -> str | dict:
        ...


@dataclass(frozen=True)
class AgentRunResult:
    agent_key: str
    conclusion: str | None
    score: int | None
    confidence: str
    content_md: str
    structured: dict
    failed: bool = False


class FakeAIClient:
    def __init__(self, responses: dict[str, str | dict] | None = None) -> None:
        self.responses = responses or {}
        self.calls: dict[str, dict] = {}

    def run_agent(
        self,
        *,
        agent: ResearchAgentSpec,
        report_context: dict,
        evidence_context: list[dict],
        upstream_outputs: dict[str, dict],
    ) -> str | dict:
        self.calls[agent.key] = {
            "prompt": build_agent_prompt(
                agent=agent,
                report_context=report_context,
                evidence_context=evidence_context,
                upstream_outputs=upstream_outputs,
            ),
            "upstream_outputs": dict(upstream_outputs),
        }
        if agent.key in self.responses:
            return self.responses[agent.key]
        base = {
            "conclusion": "watch", "score": 5, "confidence": "medium",
            "claims": [], "risks": [], "missing_data": [],
            "content_md": f"{agent.display_name} 初步观点：{agent.mandate}",
        }
        if agent.key == "market_sentiment":
            subject = report_context.get("subject_name", "")
            base["sentiment_evidence"] = [
                {"source_type": "news_search", "title": f"{subject} 新闻",
                 "tone": "positive", "score": 0.4,
                 "observed_at": report_context.get("now_iso", "2026-01-10T00:00:00+00:00"),
                 "claim": "近期正面报道"}
            ]
        if agent.key == "financial_valuation":
            base["eps"] = "5.00"
            base["scenarios"] = [
                {"name": "bear", "growth_rate": "0.05", "exit_pe": "10", "years": 3},
                {"name": "base", "growth_rate": "0.10", "exit_pe": "15", "years": 3},
                {"name": "bull", "growth_rate": "0.18", "exit_pe": "20", "years": 3},
            ]
            base["comps"] = [
                {"name": "Peer A", "ticker": "AAA", "metric_name": "pe",
                 "metric_value": "14", "source_url": "https://example.com/peer-a"}
            ]
        return base


def run_structured_agent(
    *,
    agent: ResearchAgentSpec,
    client: ResearchAIClient,
    report_context: dict,
    evidence_context: list[dict],
    upstream_outputs: dict[str, dict],
    valid_evidence_ids: set[str],
) -> AgentRunResult:
    try:
        raw = client.run_agent(
            agent=agent,
            report_context=report_context,
            evidence_context=evidence_context,
            upstream_outputs=upstream_outputs,
        )
        payload = _parse_agent_payload(raw)
        _validate_claim_evidence(payload, valid_evidence_ids)
    except ValueError as exc:
        return AgentRunResult(
            agent_key=agent.key,
            conclusion="insufficient_data",
            score=None,
            confidence="low",
            content_md=f"{agent.key} failed: {exc}",
            structured={"status": "failed", "error": str(exc)},
            failed=True,
        )

    return AgentRunResult(
        agent_key=agent.key,
        conclusion=payload.get("conclusion"),
        score=payload.get("score"),
        confidence=payload.get("confidence", "medium"),
        content_md=payload["content_md"],
        structured={**payload, "status": "ok"},
    )


def _parse_agent_payload(raw: str | dict) -> dict:
    if isinstance(raw, str):
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid agent json: {exc.msg}") from None
    else:
        payload = raw

    if not isinstance(payload, dict):
        raise ValueError("agent output must be a JSON object")
    if not payload.get("content_md"):
        raise ValueError("agent output missing content_md")
    payload.setdefault("claims", [])
    payload.setdefault("risks", [])
    payload.setdefault("missing_data", [])
    return payload


def _validate_claim_evidence(payload: dict, valid_evidence_ids: set[str]) -> None:
    for claim in payload.get("claims", []):
        if not isinstance(claim, dict):
            raise ValueError(f"claim must be a JSON object, got {type(claim).__name__}")
        for evidence_id in claim.get("evidence_ids", []):
            if evidence_id not in valid_evidence_ids:
                raise ValueError(f"invalid evidence reference: {evidence_id}")
