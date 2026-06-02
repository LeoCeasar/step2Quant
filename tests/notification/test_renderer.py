from datetime import UTC, datetime
from types import SimpleNamespace

from step2quant.notification.renderer import (
    DigestFailure,
    DigestGroup,
    DigestPayload,
    render_digest,
)


def _article(title, url, dt=None):
    return SimpleNamespace(title=title, url=url, published_at=dt)


def test_renders_html_and_text():
    payload = DigestPayload(
        run_date="2026-06-01",
        groups=[
            DigestGroup(source=SimpleNamespace(name="SSRN"),
                        items=[_article("Paper A", "https://ssrn/a",
                                        datetime(2026, 6, 1, 10, 0, tzinfo=UTC))]),
            DigestGroup(source=SimpleNamespace(name="Seeking Alpha"),
                        items=[_article("Why TSLA", "https://sa/x")]),
        ],
        failures=[DigestFailure(source="kirk", error_short="Timeout")],
    )
    html, text = render_digest(payload)
    assert "SSRN" in html and "Seeking Alpha" in html
    assert "Paper A" in html and "Why TSLA" in html
    assert "kirk" in html and "Timeout" in html
    assert "<style>" not in html       # require inline css only
    assert html.count("<table") >= 1

    assert "## SSRN" in text
    assert "Paper A" in text
    assert "https://ssrn/a" in text


def test_empty_payload_predicate():
    from step2quant.notification.renderer import should_send
    assert should_send(DigestPayload(run_date="x", groups=[], failures=[])) is False
    assert should_send(DigestPayload(run_date="x",
        groups=[DigestGroup(source=SimpleNamespace(name="n"), items=[_article("t","u")])],
        failures=[])) is True


def test_subject_alert_prefix():
    from step2quant.notification.renderer import build_subject
    s = build_subject(date="2026-06-01", count=23, alert=False,
                     template="step2Quant Daily — {date} · {count} new")
    assert s == "step2Quant Daily — 2026-06-01 · 23 new"
    s2 = build_subject(date="2026-06-01", count=23, alert=True,
                      template="step2Quant Daily — {date} · {count} new")
    assert s2.startswith("[ALERT] ")
