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
    assert "current_price" in prompt
    assert "probability" in prompt


def test_catalyst_agent_prompt_requests_timeline_and_risk_matrix():
    prompt = _prompt("catalyst_analyst")
    assert "catalysts" in prompt
    assert "expected_date" in prompt
    assert "risk_matrix" in prompt


def test_macro_agent_prompt_requests_policy_fields():
    prompt = _prompt("macro_policy")
    assert "macro_policy" in prompt
    assert "rate_environment" in prompt
    assert "policy_risk" in prompt


def test_technical_agent_prompt_requests_entry_and_risk_fields():
    prompt = _prompt("technical_analysis")
    assert "technical_analysis" in prompt
    assert "support_level" in prompt
    assert "stop_loss" in prompt


def test_crypto_protocol_prompt_requests_protocol_fields():
    prompt = _prompt("crypto_protocol")
    assert "crypto_protocol" in prompt
    assert "revenue_model" in prompt
    assert "competitive_position" in prompt


def test_tokenomics_prompt_requests_supply_and_unlock_fields():
    prompt = _prompt("tokenomics")
    assert "tokenomics" in prompt
    assert "supply_model" in prompt
    assert "unlock_schedule" in prompt


def test_onchain_flow_prompt_requests_onchain_fields():
    prompt = _prompt("onchain_flow")
    assert "onchain_flow" in prompt
    assert "tvl" in prompt
    assert "exchange_netflow" in prompt


def test_plain_agent_prompt_omits_special_fields():
    prompt = _prompt("business_quality")
    assert "sentiment_evidence" not in prompt
    assert "scenarios" not in prompt
