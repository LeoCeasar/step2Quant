from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.prompts import build_agent_prompt


def _prompt(agent_key: str) -> str:
    return build_agent_prompt(
        agent=AGENT_REGISTRY[agent_key],
        report_context={"subject_name": "Tencent"},
        evidence_context=[],
        upstream_outputs={},
    )


def test_sentiment_agent_prompt_requests_sentiment_evidence():
    prompt = _prompt("market_sentiment")
    assert "sentiment_evidence" in prompt
    assert "observed_at" in prompt


def test_valuation_agent_prompt_requests_valuation_fields():
    prompt = _prompt("financial_valuation")
    assert "scenarios" in prompt
    assert "comps" in prompt
    assert "eps" in prompt


def test_plain_agent_prompt_omits_special_fields():
    prompt = _prompt("business_quality")
    assert "sentiment_evidence" not in prompt
    assert "scenarios" not in prompt
