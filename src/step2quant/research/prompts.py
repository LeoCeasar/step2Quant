from __future__ import annotations

from step2quant.research.agents import ResearchAgentSpec


def build_agent_prompt(
    *,
    agent: ResearchAgentSpec,
    report_context: dict,
    evidence_context: list[dict],
    upstream_outputs: dict[str, dict],
) -> str:
    return (
        f"Agent: {agent.display_name}\n"
        f"Mandate: {agent.mandate}\n"
        f"Report: {report_context}\n"
        f"Evidence: {evidence_context}\n"
        f"Upstream outputs: {list(upstream_outputs)}\n"
        "Return JSON with conclusion, score, confidence, claims, risks, "
        "missing_data, and content_md."
    )
