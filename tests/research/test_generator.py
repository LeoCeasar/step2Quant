from step2quant.research import repository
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
