from contextlib import contextmanager

from click.testing import CliRunner

from step2quant.core.config import AISettings, Settings
from step2quant.signals import cli
from step2quant.signals.ai import OpenAIResponsesClient


@contextmanager
def _fake_session_scope(_engine):
    yield object()


def test_score_pending_command(monkeypatch):
    monkeypatch.setattr(cli, "create_engine_from_url", lambda _url: object())
    monkeypatch.setattr(cli, "session_scope", _fake_session_scope)
    monkeypatch.setattr(cli, "score_pending_articles", lambda _s, limit: 3)

    result = CliRunner().invoke(cli.main, ["score-pending", "--limit", "10"])

    assert result.exit_code == 0
    assert "scored 3 pending articles" in result.output


def test_analyze_pending_command(monkeypatch):
    monkeypatch.setattr(cli, "create_engine_from_url", lambda _url: object())
    monkeypatch.setattr(cli, "session_scope", _fake_session_scope)
    monkeypatch.setattr(cli, "_configured_ai_client", lambda _settings: object())
    monkeypatch.setattr(cli, "analyze_pending_articles", lambda _s, _client, **_kwargs: 2)

    result = CliRunner().invoke(cli.main, ["analyze-pending", "--limit", "5"])

    assert result.exit_code == 0
    assert "analyzed 2 pending articles" in result.output


def test_rebuild_clusters_command(monkeypatch):
    monkeypatch.setattr(cli, "create_engine_from_url", lambda _url: object())
    monkeypatch.setattr(cli, "session_scope", _fake_session_scope)
    monkeypatch.setattr(cli, "rebuild_clusters", lambda _s, since=None: 4)

    result = CliRunner().invoke(cli.main, ["rebuild-clusters", "--since", "2026-06-01"])

    assert result.exit_code == 0
    assert "created 4 signal clusters" in result.output


def test_run_pipeline_command_executes_score_analyze_and_cluster(monkeypatch):
    calls = []

    monkeypatch.setattr(cli, "create_engine_from_url", lambda _url: object())
    monkeypatch.setattr(cli, "session_scope", _fake_session_scope)
    monkeypatch.setattr(cli, "_configured_ai_client", lambda _settings: object())

    def fake_score(_s, limit):
        calls.append(("score", limit))
        return 3

    def fake_analyze(_s, _client, **kwargs):
        calls.append(("analyze", kwargs["limit"]))
        return 2

    def fake_rebuild(_s, since=None):
        calls.append(("rebuild", since))
        return 1

    monkeypatch.setattr(cli, "score_pending_articles", fake_score)
    monkeypatch.setattr(cli, "analyze_pending_articles", fake_analyze)
    monkeypatch.setattr(cli, "rebuild_clusters", fake_rebuild)

    result = CliRunner().invoke(cli.main, ["run-pipeline", "--limit", "20"])

    assert result.exit_code == 0
    assert calls == [("score", 20), ("analyze", 20), ("rebuild", None)]
    assert "scored 3, analyzed 2, created 1 clusters" in result.output


def test_configured_ai_client_uses_openai_responses_settings():
    settings = Settings(
        ai=AISettings(
            enabled=True,
            model="gpt-test",
            api_key="sk-test",
            base_url="https://api.example.com/v1",
        )
    )

    client = cli._configured_ai_client(settings)

    assert isinstance(client, OpenAIResponsesClient)
    assert client.model == "gpt-test"


def test_configured_ai_client_requires_api_key_when_enabled():
    settings = Settings(ai=AISettings(enabled=True, model="gpt-test", api_key=""))

    result = CliRunner().invoke(cli.main, ["analyze-pending"])

    assert result.exit_code != 0
    assert cli._configured_ai_client
    try:
        cli._configured_ai_client(settings)
    except Exception as exc:
        assert "OPENAI_API_KEY" in str(exc)
