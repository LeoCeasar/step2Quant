from __future__ import annotations

from step2quant.research.agents import ResearchAgentSpec


def build_agent_prompt(
    *,
    agent: ResearchAgentSpec,
    report_context: dict,
    evidence_context: list[dict],
    upstream_outputs: dict[str, dict],
) -> str:
    base = (
        f"Agent: {agent.display_name}\n"
        f"Mandate: {agent.mandate}\n"
        f"Report: {report_context}\n"
        f"Evidence: {evidence_context}\n"
        f"Upstream outputs: {list(upstream_outputs)}\n"
        "Return JSON with conclusion, score, confidence, claims, risks, "
        "missing_data, and content_md."
    )
    return base + _extra_fields_instruction(agent.key)


def _extra_fields_instruction(agent_key: str) -> str:
    if agent_key == "market_sentiment":
        return (
            "\n额外返回 sentiment_evidence: 一个数组，每项含 source_type, title, "
            "tone(positive|neutral|negative), score(-1..1 的数值), "
            "observed_at(ISO8601 含时区), claim。"
        )
    if agent_key == "financial_valuation":
        return (
            "\n额外返回 current_price(字符串数值)、eps(字符串数值)、scenarios(数组，"
            "每项含 name, growth_rate, exit_pe, years, probability)、comps(数组，"
            "每项含 name, ticker, metric_name, metric_value, source_url)。"
        )
    if agent_key == "catalyst_analyst":
        return (
            "\n额外返回 catalysts(数组，每项含 event, expected_date, direction, "
            "impact, probability, evidence_ids) 和 risk_matrix(数组，每项含 risk, "
            "impact, probability, mitigation)。"
        )
    if agent_key == "technical_analysis":
        return (
            "\n额外返回 technical_analysis 对象，含 status(ready|insufficient_data), "
            "trend, support_level, resistance_level, stop_loss, indicators, summary。"
        )
    if agent_key == "macro_policy":
        return (
            "\n额外返回 macro_policy 对象，含 rate_environment, liquidity, "
            "policy_risk, summary。"
        )
    if agent_key == "crypto_protocol":
        return (
            "\n额外返回 crypto_protocol 对象，含 status(ready|insufficient_data), "
            "network, product, revenue_model, competitive_position, summary。"
        )
    if agent_key == "tokenomics":
        return (
            "\n额外返回 tokenomics 对象，含 status(ready|insufficient_data), "
            "supply_model, utility, unlock_schedule, holder_concentration, summary。"
        )
    if agent_key == "onchain_flow":
        return (
            "\n额外返回 onchain_flow 对象，含 status(ready|insufficient_data), "
            "tvl, active_addresses, protocol_revenue, exchange_netflow, summary。"
        )
    return ""
