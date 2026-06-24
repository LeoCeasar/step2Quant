from datetime import UTC, datetime
from types import SimpleNamespace

from step2quant.notification.renderer import DigestGroup, DigestPayload, render_digest


def _article(**kwargs):
    values = {
        "url": "https://e/a",
        "title": "标题A",
        "ai_summary": "一句话摘要",
        "published_at": datetime(2026, 6, 19, 8, 0, tzinfo=UTC),
    }
    values.update(kwargs)
    return SimpleNamespace(**values)


def test_html_and_text_include_ai_summary():
    group = DigestGroup(source=SimpleNamespace(name="来源X"), items=[_article()])
    payload = DigestPayload(run_date="2026-06-19", groups=[group], failures=[])

    html, text = render_digest(payload)

    assert "一句话摘要" in html
    assert "一句话摘要" in text


def test_article_without_summary_still_renders():
    group = DigestGroup(
        source=SimpleNamespace(name="来源X"),
        items=[_article(ai_summary=None)],
    )
    payload = DigestPayload(run_date="2026-06-19", groups=[group], failures=[])

    html, text = render_digest(payload)

    assert "标题A" in html
    assert "标题A" in text
