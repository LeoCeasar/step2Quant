from contextlib import contextmanager

from click.testing import CliRunner

from step2quant.core.config import AISettings, Settings
from step2quant.signals import cli


def test_summarize_pending_command_invokes_summarizer(monkeypatch):
    settings = Settings(
        ai=AISettings(
            enabled=True,
            model="m",
            api_key="k",
            base_url="https://e/v1",
            api_style="chat_completions",
        )
    )
    monkeypatch.setattr(cli, "load_settings", lambda: settings)
    monkeypatch.setattr(cli, "create_engine_from_url", lambda _url: object())

    fake_session = object()

    @contextmanager
    def fake_scope(_engine):
        yield fake_session

    monkeypatch.setattr(cli, "session_scope", fake_scope)
    monkeypatch.setattr(cli, "_configured_ai_client", lambda _settings: object())

    captured = {}

    def fake_summarize(session, client, *, limit, max_age_days):
        captured["session"] = session
        captured["client"] = client
        captured["limit"] = limit
        captured["max_age_days"] = max_age_days
        return 7

    monkeypatch.setattr(cli, "summarize_pending_articles", fake_summarize, raising=False)

    result = CliRunner().invoke(
        cli.main,
        ["summarize-pending", "--limit", "30", "--max-age-days", "5"],
    )

    assert result.exit_code == 0
    assert captured["session"] is fake_session
    assert captured["limit"] == 30
    assert captured["max_age_days"] == 5
    assert "summarized 7" in result.output
