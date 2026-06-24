from contextlib import contextmanager
from datetime import UTC, datetime

from click.testing import CliRunner
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from step2quant.core.config import AISettings, Settings
from step2quant.core.models import Base, PipelineRun
from step2quant.signals import cli
from step2quant.signals.ai import OpenAIResponsesClient


@contextmanager
def _fake_session_scope(_engine):
    class FakeSession:
        def add(self, _value):
            pass

        def flush(self):
            pass

    yield FakeSession()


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
    monkeypatch.setattr(cli, "auto_create_event_candidates", lambda _s: 2)

    result = CliRunner().invoke(cli.main, ["run-pipeline", "--limit", "20"])

    assert result.exit_code == 0
    assert calls == [("score", 20), ("analyze", 20), ("rebuild", None)]
    assert "scored 3, analyzed 2, created 1 clusters, 2 candidates" in result.output


def test_run_pipeline_records_pipeline_run(monkeypatch):
    class FakeSession:
        def __init__(self):
            self.added = []

        def add(self, value):
            self.added.append(value)

        def flush(self):
            pass

    fake_session = FakeSession()

    @contextmanager
    def fake_scope(_engine):
        yield fake_session

    monkeypatch.setattr(cli, "create_engine_from_url", lambda _url: object())
    monkeypatch.setattr(cli, "session_scope", fake_scope)
    monkeypatch.setattr(cli, "_configured_ai_client", lambda _settings: object())
    monkeypatch.setattr(cli, "score_pending_articles", lambda _s, limit: 3)
    monkeypatch.setattr(cli, "analyze_pending_articles", lambda _s, _client, **_kwargs: 2)
    monkeypatch.setattr(cli, "rebuild_clusters", lambda _s, since=None: 1)
    monkeypatch.setattr(cli, "auto_create_event_candidates", lambda _s: 0)

    result = CliRunner().invoke(cli.main, ["run-pipeline", "--limit", "20"])

    assert result.exit_code == 0
    run = next(item for item in fake_session.added if isinstance(item, PipelineRun))
    assert run.run_type == "signals"
    assert run.status == "success"
    assert run.scored_count == 3
    assert run.analyzed_count == 2
    assert run.cluster_count == 1
    assert run.started_at is not None
    assert run.finished_at is not None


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
    assert client.api_style == "responses"


def test_configured_ai_client_uses_chat_completions_api_style():
    settings = Settings(
        ai=AISettings(
            enabled=True,
            model="glm-test",
            api_key="sk-test",
            base_url="https://api.example.com/v1",
            api_style="chat_completions",
        )
    )

    client = cli._configured_ai_client(settings)

    assert isinstance(client, OpenAIResponsesClient)
    assert client.api_style == "chat_completions"


def test_configured_ai_client_requires_api_key_when_enabled(monkeypatch):
    settings = Settings(ai=AISettings(enabled=True, model="gpt-test", api_key=""))
    # Isolate from the developer's real config/secrets.env, which may carry a key.
    monkeypatch.setattr(cli, "load_settings", lambda: settings)

    result = CliRunner().invoke(cli.main, ["analyze-pending"])

    assert result.exit_code != 0
    assert "OPENAI_API_KEY" in result.output


def test_doctor_reports_ai_configuration(monkeypatch):
    monkeypatch.setattr(
        cli,
        "load_settings",
        lambda: Settings(
            ai=AISettings(
                enabled=True,
                model="gpt-test",
                api_key="sk-test",
                base_url="https://api.example.com/v1",
                min_heuristic_score=7,
                max_articles_per_run=25,
            )
        ),
    )

    result = CliRunner().invoke(cli.main, ["doctor"])

    assert result.exit_code == 0
    assert "AI enabled: yes" in result.output
    assert "model: gpt-test" in result.output
    assert "base_url: https://api.example.com/v1" in result.output
    assert "api_style: responses" in result.output
    assert "min_heuristic_score: 7" in result.output


def test_doctor_live_reports_runtime_status(monkeypatch):
    run = {
        "status": "success",
        "scored_count": 3,
        "analyzed_count": 2,
        "cluster_count": 1,
    }
    monkeypatch.setattr(
        cli,
        "load_settings",
        lambda: Settings(
            ai=AISettings(enabled=True, model="gpt-test", api_key="sk-test"),
        ),
    )
    monkeypatch.setattr(cli, "create_engine_from_url", lambda _url: object())
    monkeypatch.setattr(cli, "session_scope", _fake_session_scope)
    monkeypatch.setattr(
        cli,
        "_live_runtime_status",
        lambda _s: {
            "source_count": 12,
            "pending_article_count": 4,
            "latest_pipeline_run": run,
        },
    )

    result = CliRunner().invoke(cli.main, ["doctor", "--live"])

    assert result.exit_code == 0
    assert "DB status: ok" in result.output
    assert "source count: 12" in result.output
    assert "pending article count: 4" in result.output
    assert "latest pipeline run: success" in result.output


def test_doctor_live_reports_real_pipeline_run_after_session_commit(monkeypatch, postgresql):
    url = (
        f"postgresql+psycopg://{postgresql.info.user}:@"
        f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    )
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(
            PipelineRun(
                run_type="signals",
                status="failed",
                scored_count=0,
                analyzed_count=0,
                cluster_count=0,
                error="AI provider response is not valid JSON",
                started_at=datetime(2026, 6, 17, 10, tzinfo=UTC),
                finished_at=datetime(2026, 6, 17, 10, 1, tzinfo=UTC),
            )
        )
        s.commit()

    @contextmanager
    def real_scope(_engine):
        with Session(engine) as s:
            yield s
            s.commit()

    monkeypatch.setattr(
        cli,
        "load_settings",
        lambda: Settings(ai=AISettings(enabled=True, model="gpt-test", api_key="sk-test")),
    )
    monkeypatch.setattr(cli, "create_engine_from_url", lambda _url: engine)
    monkeypatch.setattr(cli, "session_scope", real_scope)

    result = CliRunner().invoke(cli.main, ["doctor", "--live"])

    assert result.exit_code == 0
    assert "latest pipeline run: failed" in result.output


def test_doctor_fails_when_ai_enabled_without_model(monkeypatch):
    monkeypatch.setattr(
        cli,
        "load_settings",
        lambda: Settings(ai=AISettings(enabled=True, api_key="sk-test", model="")),
    )

    result = CliRunner().invoke(cli.main, ["doctor"])

    assert result.exit_code != 0
    assert "STEP2QUANT_AI_MODEL" in result.output
