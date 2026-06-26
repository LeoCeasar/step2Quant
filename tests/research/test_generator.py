from step2quant.research import generator, repository
from step2quant.research.ai import FakeAIClient, ResearchLLMClient
from step2quant.research.generator import generate_report


def test_generate_report_creates_agent_outputs_audit_and_markdown(session):
    report = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={"horizon": "3-5y"},
    )
    session.commit()

    generated = generate_report(session, report.id, user_notes="关注微信生态和AI投入")
    session.commit()

    assert generated.status == "ready"
    assert generated.recommendation in {"buy", "watch", "avoid", "insufficient_data"}
    assert "## 一句话结论" in generated.body_md
    assert "## 市场情绪与催化剂" in generated.body_md
    assert "## 多 Agent 分歧表" in generated.body_md
    assert generated.evidence_items
    assert generated.agent_outputs
    assert generated.audits


def test_default_ai_client_is_fake_when_ai_disabled(monkeypatch):
    class _Settings:
        class ai:
            enabled = False
            api_key = ""
            model = ""
            base_url = ""
            api_style = "chat_completions"

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    assert isinstance(generator._default_ai_client(), FakeAIClient)


def test_default_ai_client_is_real_when_configured(monkeypatch):
    class _Settings:
        class ai:
            enabled = True
            api_key = "k"
            model = "gpt-x"
            base_url = "https://api.example.com/v1"
            api_style = "chat_completions"

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    client = generator._default_ai_client()
    assert isinstance(client, ResearchLLMClient)
    assert client.model == "gpt-x"
