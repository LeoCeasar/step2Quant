def test_create_each_supported_research_report_type(client):
    payloads = [
        {"report_type": "company_deep_dive", "subject_name": "Tencent"},
        {
            "report_type": "earnings_update",
            "subject_name": "Tencent",
            "brief": {"reporting_period": "2026Q1"},
        },
        {
            "report_type": "industry_funnel",
            "subject_name": "AI Software",
            "brief": {"industry_or_theme": "AI software"},
        },
        {
            "report_type": "ic_memo",
            "subject_name": "Tencent",
            "brief": {"decision_under_review": "是否进入观察名单"},
        },
        {
            "report_type": "price_move",
            "subject_name": "Tencent",
            "brief": {"price_move_context": "单日上涨 8%"},
        },
    ]

    for payload in payloads:
        response = client.post("/api/research/reports", json=payload)
        assert response.status_code == 201
        assert response.json()["report_type"] == payload["report_type"]


def test_report_type_required_brief_fields_return_422(client):
    response = client.post(
        "/api/research/reports",
        json={"report_type": "earnings_update", "subject_name": "Tencent", "brief": {}},
    )

    assert response.status_code == 422
    assert "reporting_period" in response.text
