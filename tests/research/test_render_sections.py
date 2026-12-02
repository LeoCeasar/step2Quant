from step2quant.research.render_sections import (
    render_catalyst_section,
    render_macro_policy_section,
    render_risk_matrix_section,
    render_sentiment_section,
    render_technical_section,
    render_valuation_section,
)


def test_render_sentiment_section_with_data():
    md = render_sentiment_section({
        "sentiment_label": "positive", "score": 0.4, "drivers": ["新品发布"],
        "contradictions": [], "window_start": "2026-01-01T00:00:00+00:00",
        "window_end": "2026-01-31T00:00:00+00:00", "expires_at": "2026-02-28T00:00:00+00:00",
    })
    assert "positive" in md and "新品发布" in md


def test_render_sentiment_section_empty():
    assert "暂无" in render_sentiment_section(None)


def test_render_valuation_section_three_scenarios():
    md = render_valuation_section({
        "status": "ready",
        "three_scenario": [{"name": "bull", "target_eps": "8.00", "target_price": "160.00"}],
        "comps": [], "warnings": [],
    })
    assert "bull" in md and "160.00" in md


def test_render_valuation_section_expected_upside():
    md = render_valuation_section({
        "status": "ready",
        "current_price": "100",
        "weighted_target_price": "115.00",
        "expected_upside_pct": "15.00",
        "three_scenario": [
            {"name": "base", "target_eps": "5.00", "target_price": "100.00",
             "probability": "0.5"}
        ],
        "comps": [],
    })
    assert "概率加权目标价" in md
    assert "15.00%" in md


def test_render_catalyst_and_risk_sections():
    catalyst_md = render_catalyst_section([
        {"event": "Q2 earnings", "expected_date": "2026-08", "direction": "positive",
         "impact": "high", "probability": 0.6}
    ])
    risk_md = render_risk_matrix_section([
        {"risk": "regulatory pressure", "impact": "high", "probability": 0.4,
         "mitigation": "track policy updates"}
    ])
    assert "Q2 earnings" in catalyst_md
    assert "regulatory pressure" in risk_md


def test_render_macro_policy_section():
    md = render_macro_policy_section({
        "rate_environment": "easing",
        "liquidity": "improving",
        "policy_risk": "medium",
        "summary": "降息周期改善风险偏好。",
    })
    assert "easing" in md
    assert "降息周期" in md


def test_render_technical_section():
    md = render_technical_section({
        "status": "ready",
        "trend": "uptrend",
        "support_level": "95",
        "resistance_level": "120",
        "stop_loss": "90",
        "summary": "回撤到支撑区更有性价比。",
    })
    assert "uptrend" in md
    assert "90" in md
    assert "支撑区" in md
