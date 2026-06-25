from step2quant.research import repository
from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.ai import FakeAIClient, run_structured_agent
from step2quant.research.generator import generate_report


def _create_report(session):
    report = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={},
    )
    session.commit()
    return report


def test_fake_ai_client_output_is_persisted_to_agent_outputs(session):
    report = _create_report(session)
    client = FakeAIClient(
        responses={
            "business_quality": {
                "conclusion": "watch",
                "score": 7,
                "confidence": "medium",
                "claims": [{"claim": "微信生态有网络效应。", "evidence_ids": []}],
                "risks": ["监管"],
                "missing_data": ["分部利润"],
                "content_md": "生意质量：微信生态仍有网络效应。",
            }
        }
    )

    generated = generate_report(session, report.id, ai_client=client)
    session.commit()

    business_output = next(
        output for output in generated.agent_outputs if output.agent_key == "business_quality"
    )
    assert business_output.content_md == "生意质量：微信生态仍有网络效应。"
    assert business_output.structured["claims"][0]["claim"] == "微信生态有网络效应。"
    assert business_output.score == 7


def test_malformed_ai_output_creates_failed_agent_output_and_audit_warning(session):
    report = _create_report(session)
    client = FakeAIClient(responses={"business_quality": "{not json"})

    generated = generate_report(session, report.id, ai_client=client)
    session.commit()

    business_output = next(
        output for output in generated.agent_outputs if output.agent_key == "business_quality"
    )
    assert business_output.structured["status"] == "failed"
    assert "invalid agent json" in business_output.content_md
    assert any("business_quality failed" in (audit.notes or "") for audit in generated.audits)


def test_agent_cannot_cite_evidence_ids_that_do_not_exist(session):
    report = _create_report(session)
    client = FakeAIClient(
        responses={
            "business_quality": {
                "conclusion": "watch",
                "score": 7,
                "confidence": "medium",
                "claims": [{"claim": "未经证据支持的主张", "evidence_ids": ["missing-id"]}],
                "risks": [],
                "missing_data": [],
                "content_md": "引用了不存在的证据。",
            }
        }
    )

    generated = generate_report(session, report.id, ai_client=client)
    session.commit()

    business_output = next(
        output for output in generated.agent_outputs if output.agent_key == "business_quality"
    )
    assert business_output.structured["status"] == "failed"
    assert "invalid evidence reference" in business_output.content_md


def test_synthesis_agent_receives_prior_agent_outputs(session):
    report = _create_report(session)
    client = FakeAIClient()

    generate_report(session, report.id, ai_client=client)

    report_writer_call = client.calls["report_writer"]
    assert "business_quality" in report_writer_call["upstream_outputs"]
    assert "risk_red_team" in report_writer_call["upstream_outputs"]


def test_non_dict_claims_recorded_as_failure_not_crash():
    spec = AGENT_REGISTRY["evidence_analyst"]
    client = FakeAIClient(responses={
        "evidence_analyst": {"content_md": "x", "claims": ["not a dict"]}
    })
    result = run_structured_agent(
        agent=spec, client=client, report_context={}, evidence_context=[],
        upstream_outputs={}, valid_evidence_ids=set(),
    )
    assert result.failed is True
    assert result.structured["status"] == "failed"
