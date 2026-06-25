import pytest

from step2quant.research.quality_screen import (
    ChecklistRow,
    CompanyQualityInput,
    build_deep_dive_candidates,
    rank_quality_screen,
    run_quality_screen,
    validate_checklist_rows,
)
from step2quant.research.templates import render_report_template
from step2quant.research.workflows import get_workflow


def test_company_with_missing_fcf_evidence_gets_gray_not_pass():
    result = run_quality_screen(
        CompanyQualityInput(
            name="Tencent",
            ticker="0700",
            metrics={"roe": 0.22, "debt_to_equity": 0.2},
            evidence_by_metric={"roe": ["e1"], "debt_to_equity": ["e2"]},
        )
    )

    assert result.status == "gray"
    assert "missing FCF evidence" in result.reasons


def test_red_flag_governance_evidence_creates_hard_fail():
    result = run_quality_screen(
        CompanyQualityInput(
            name="BadCo",
            ticker="BAD",
            metrics={"roe": 0.25, "fcf": 100, "debt_to_equity": 0.1},
            evidence_by_metric={"roe": ["e1"], "fcf": ["e2"], "debt_to_equity": ["e3"]},
            governance_red_flags=["fraud investigation"],
        )
    )

    assert result.status == "fail"
    assert "governance red flag: fraud investigation" in result.reasons


def test_multi_company_screen_returns_ranked_table():
    results = rank_quality_screen(
        [
            CompanyQualityInput(
                name="A",
                ticker="A",
                metrics={"roe": 0.20, "fcf": 100, "debt_to_equity": 0.2},
                evidence_by_metric={"roe": ["e1"], "fcf": ["e2"], "debt_to_equity": ["e3"]},
            ),
            CompanyQualityInput(
                name="B",
                ticker="B",
                metrics={"roe": 0.10, "fcf": 100, "debt_to_equity": 0.2},
                evidence_by_metric={"roe": ["e1"], "fcf": ["e2"], "debt_to_equity": ["e3"]},
            ),
        ]
    )

    assert [result.name for result in results] == ["A", "B"]


def test_checklist_rows_require_evidence_or_assumption_label():
    with pytest.raises(ValueError, match="requires evidence or assumption"):
        validate_checklist_rows(
            [
                ChecklistRow(
                    item="Has durable moat",
                    status="pass",
                    evidence_ids=[],
                    assumption=False,
                )
            ]
        )


def test_quality_screen_output_can_feed_company_deep_dive_workflow():
    results = rank_quality_screen(
        [
            CompanyQualityInput(
                name="Tencent",
                ticker="0700",
                metrics={"roe": 0.20, "fcf": 100, "debt_to_equity": 0.2},
                evidence_by_metric={"roe": ["e1"], "fcf": ["e2"], "debt_to_equity": ["e3"]},
            )
        ]
    )

    assert build_deep_dive_candidates(results) == [{"subject_name": "Tencent", "ticker": "0700"}]
    workflow = get_workflow("quality_screen")
    markdown = render_report_template(
        "quality_screen",
        {"title": "质量筛选", "ranked_rows": "| Tencent | pass | 90 |"},
    )
    assert workflow.template_key == "quality_screen"
    assert "Buffett Checklist" in markdown


def test_empty_fcf_evidence_is_gray_not_pass():
    company = CompanyQualityInput(
        name="X", ticker="X", metrics={"roe": 0.2, "debt_to_equity": 0.3},
        evidence_by_metric={"fcf": []},
    )
    result = run_quality_screen(company)
    assert result.status == "gray"
