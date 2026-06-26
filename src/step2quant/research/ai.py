from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol

import httpx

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
            base["current_price"] = "100.00"
            base["eps"] = "5.00"
            base["scenarios"] = [
                {"name": "bear", "growth_rate": "0.05", "exit_pe": "10", "years": 3,
                 "probability": "0.25"},
                {"name": "base", "growth_rate": "0.10", "exit_pe": "15", "years": 3,
                 "probability": "0.50"},
                {"name": "bull", "growth_rate": "0.18", "exit_pe": "20", "years": 3,
                 "probability": "0.25"},
            ]
            base["comps"] = [
                {"name": "Peer A", "ticker": "AAA", "metric_name": "pe",
                 "metric_value": "14", "source_url": "https://example.com/peer-a"}
            ]
        if agent.key == "catalyst_analyst":
            base["catalysts"] = [
                {"event": "下一次财报", "expected_date": "未来3-6个月",
                 "direction": "positive", "impact": "medium", "probability": 0.5,
                 "evidence_ids": []}
            ]
            base["risk_matrix"] = [
                {"risk": "监管或竞争压力超预期", "impact": "high", "probability": 0.35,
                 "mitigation": "跟踪监管公告、行业价格竞争和利润率变化"}
            ]
        if agent.key == "technical_analysis":
            base["technical_analysis"] = {
                "status": "insufficient_data",
                "trend": "unknown",
                "support_level": None,
                "resistance_level": None,
                "stop_loss": None,
                "indicators": [],
                "summary": "缺少行情 OHLCV 数据，不能给出技术面入场区间或止损位。",
            }
        if agent.key == "macro_policy":
            base["macro_policy"] = {
                "rate_environment": "neutral",
                "liquidity": "neutral",
                "policy_risk": "medium",
                "summary": "宏观与政策环境暂无明确单边信号，需跟踪利率、流动性和监管变化。",
            }
        if agent.key == "crypto_protocol":
            base["crypto_protocol"] = {
                "status": "insufficient_data",
                "network": report_context.get("subject_name", ""),
                "product": None,
                "revenue_model": None,
                "competitive_position": None,
                "summary": "缺少协议收入、用户活跃和竞争格局证据，不能确认协议基本面。",
            }
        if agent.key == "tokenomics":
            base["tokenomics"] = {
                "status": "insufficient_data",
                "supply_model": None,
                "utility": None,
                "unlock_schedule": None,
                "holder_concentration": None,
                "summary": "缺少供应、解锁、持有人集中度和代币用途证据，不能确认代币经济质量。",
            }
        if agent.key == "onchain_flow":
            base["onchain_flow"] = {
                "status": "insufficient_data",
                "tvl": None,
                "active_addresses": None,
                "protocol_revenue": None,
                "exchange_netflow": None,
                "summary": "缺少链上数据源，不能确认 TVL、活跃地址、协议收入或交易所净流。",
            }
        return base


class ResearchLLMClient:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        api_style: str = "chat_completions",
        timeout: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_style = api_style
        self.timeout = timeout
        self._client = http_client or httpx.Client(timeout=timeout)

    def run_agent(
        self,
        *,
        agent: ResearchAgentSpec,
        report_context: dict,
        evidence_context: list[dict],
        upstream_outputs: dict[str, dict],
    ) -> str:
        prompt = build_agent_prompt(
            agent=agent,
            report_context=report_context,
            evidence_context=evidence_context,
            upstream_outputs=upstream_outputs,
        )
        try:
            if self.api_style == "responses":
                return self._call_responses(prompt)
            return self._call_chat_completions(prompt)
        except httpx.HTTPError as exc:
            raise ValueError(f"research LLM call failed: {exc}") from exc

    def _call_chat_completions(self, prompt: str) -> str:
        response = self._client.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "你是严谨的投研分析 agent。只返回一个合法 JSON 对象，"
                            "不要 markdown 代码块、不要解释。"
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0,
            },
        )
        response.raise_for_status()
        return _extract_chat_text(_decode_llm_json(response))

    def _call_responses(self, prompt: str) -> str:
        response = self._client.post(
            f"{self.base_url}/responses",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "instructions": "只返回一个合法 JSON 对象，不要解释。",
                "input": prompt,
                "store": False,
            },
        )
        response.raise_for_status()
        return _extract_responses_text(_decode_llm_json(response))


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


def _decode_llm_json(response: httpx.Response) -> dict:
    try:
        return response.json()
    except json.JSONDecodeError as exc:
        snippet = response.text[:200].strip() or "(empty response)"
        raise ValueError(f"research LLM response is not valid JSON: {snippet}") from exc


def _extract_chat_text(data: dict) -> str:
    choices = data.get("choices") or []
    if choices:
        content = (choices[0].get("message") or {}).get("content")
        if isinstance(content, str) and content:
            return content
    raise ValueError("research LLM chat completion missing message content")


def _extract_responses_text(data: dict) -> str:
    for item in data.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text" and "text" in content:
                return content["text"]
    if isinstance(data.get("output_text"), str) and data["output_text"]:
        return data["output_text"]
    raise ValueError("research LLM responses payload missing output text")
