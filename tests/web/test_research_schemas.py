from step2quant.web.schemas import ResearchReportCreate, ResearchReportDetail


def test_research_report_create_defaults_to_company_deep_dive():
    payload = ResearchReportCreate(subject_name="Tencent")

    assert payload.report_type == "company_deep_dive"
    assert payload.title is None
    assert payload.brief == {}


def test_research_report_detail_has_nested_artifacts():
    fields = ResearchReportDetail.model_fields

    assert "agent_outputs" in fields
    assert "evidence_items" in fields
    assert "audits" in fields
    assert "exports" in fields
