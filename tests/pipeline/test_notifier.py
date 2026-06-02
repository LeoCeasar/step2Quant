from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest

from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.core.models import Article, Base, Source
from step2quant.notification.email import EmailConfig
from step2quant.pipeline.notifier import build_digest_payload, run_notifier


def _engine(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    return engine


def test_build_digest_groups_by_source(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        s1 = Source(slug="a", name="A", adapter="rss")
        s2 = Source(slug="b", name="B", adapter="rss")
        s.add(s1)
        s.add(s2)
        s.flush()
        for i, src in enumerate([s1, s1, s2]):
            s.add(
                Article(
                    source_id=src.id,
                    external_id=f"e{i}",
                    url=f"http://x/{i}",
                    title=f"T{i}",
                    published_at=datetime.now(UTC),
                )
            )
    with session_scope(engine) as s:
        payload = build_digest_payload(s, max_items=200)
    assert payload.total == 3
    assert len(payload.groups) == 2
    titles_a = [
        a.title
        for a in [g for g in payload.groups if g.source.name == "A"][0].items
    ]
    assert len(titles_a) == 2


def test_run_notifier_sends_and_marks(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="a", name="A", adapter="rss")
        s.add(src)
        s.flush()
        for i in range(3):
            s.add(
                Article(source_id=src.id, external_id=f"e{i}", url=f"http://x/{i}", title=f"T{i}")
            )
    sender = MagicMock()
    cfg = EmailConfig(
        host="localhost", port=1025, username="", password="", from_addr="bot@x", to_addr="me@x"
    )
    run_notifier(engine, email_config=cfg, sender_override=sender)
    sender.send.assert_called_once()
    with session_scope(engine) as s:
        unsent = s.query(Article).filter(Article.digest_sent_at.is_(None)).count()
        assert unsent == 0


def test_run_notifier_skips_when_empty(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        s.add(Source(slug="a", name="A", adapter="rss"))
    sender = MagicMock()
    cfg = EmailConfig(
        host="localhost", port=1025, username="", password="", from_addr="bot@x", to_addr="me@x"
    )
    run_notifier(engine, email_config=cfg, sender_override=sender, empty_policy="skip")
    sender.send.assert_not_called()


def test_run_notifier_does_not_mark_when_send_fails(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="a", name="A", adapter="rss")
        s.add(src)
        s.flush()
        for i in range(3):
            s.add(
                Article(source_id=src.id, external_id=f"e{i}", url=f"http://x/{i}", title=f"T{i}")
            )
    sender = MagicMock()
    sender.send.side_effect = RuntimeError("smtp boom")
    cfg = EmailConfig(
        host="localhost", port=1025, username="", password="", from_addr="bot@x", to_addr="me@x"
    )
    with pytest.raises(RuntimeError):
        run_notifier(engine, email_config=cfg, sender_override=sender)
    with session_scope(engine) as s:
        unsent = s.query(Article).filter(Article.digest_sent_at.is_(None)).count()
        assert unsent == 3


def test_run_notifier_alerts_when_consecutive_failures_high(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        s.add(Source(slug="ok", name="OK", adapter="rss", consecutive_failures=0))
        s.add(
            Source(slug="bad", name="Bad", adapter="rss", consecutive_failures=5, last_error="boom")
        )
        src = s.query(Source).filter_by(slug="ok").one()
        s.add(Article(source_id=src.id, external_id="e", url="u", title="t"))

    sender = MagicMock()
    cfg = EmailConfig(
        host="localhost", port=1025, username="", password="", from_addr="bot@x", to_addr="me@x"
    )
    run_notifier(engine, email_config=cfg, sender_override=sender, alert_threshold=3)

    subject = sender.send.call_args.kwargs["subject"]
    assert subject.startswith("[ALERT] ")
    html = sender.send.call_args.kwargs["html"]
    assert "Bad" in html and "boom" in html
