from step2quant.research.render_sections import (
    render_sentiment_section,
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
