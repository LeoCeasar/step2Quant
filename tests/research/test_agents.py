from step2quant.research.agents import AGENT_REGISTRY, persona_agents, specialist_agents


def test_agent_registry_keeps_source_project_mapping():
    assert AGENT_REGISTRY["business_quality"].source_project == "ai-berkshire"
    assert AGENT_REGISTRY["buffett_persona"].source_project == "ai-hedge-fund"
    assert AGENT_REGISTRY["report_auditor"].source_project == "financial-services"
    assert AGENT_REGISTRY["market_sentiment"].role == "specialist"


def test_specialists_and_personas_are_separate():
    assert "business_quality" in [agent.key for agent in specialist_agents()]
    assert "buffett_persona" in [agent.key for agent in persona_agents()]
