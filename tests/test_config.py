import pytest

from step2quant.core.config import load_settings


@pytest.fixture(autouse=True)
def _isolate_from_project_secrets(tmp_path, monkeypatch):
    """Run every test in tmp_path so Pydantic Settings can't pick up the real
    config/secrets.env from the project root. Tests set their own env explicitly."""
    monkeypatch.chdir(tmp_path)
    for key in (
        "STEP2QUANT_DB_URL",
        "STEP2QUANT_SMTP_HOST",
        "STEP2QUANT_SMTP_PORT",
        "STEP2QUANT_SMTP_USER",
        "STEP2QUANT_SMTP_PASS",
        "STEP2QUANT_SMTP_FROM",
        "STEP2QUANT_SMTP_TO",
        "STEP2QUANT_SMTP_SUBJECT_TEMPLATE",
        "STEP2QUANT_OPENAI_API_KEY",
        "STEP2QUANT_AI_BASE_URL",
        "STEP2QUANT_AI_ENABLED",
        "STEP2QUANT_AI_MODEL",
        "STEP2QUANT_AI_API_STYLE",
        "STEP2QUANT_AI_MIN_HEURISTIC_SCORE",
        "STEP2QUANT_AI_MAX_ARTICLES_PER_RUN",
    ):
        monkeypatch.delenv(key, raising=False)


def test_load_settings_builds_email_from_env(tmp_path, monkeypatch):
    """All email fields come from env, not yaml."""
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("""
collector:
  enabled: true
  max_per_source_per_run: 30
notifier:
  enabled: true
  max_per_digest: 200
  empty_digest_policy: skip
fetch:
  min_delay: 3.0
  max_delay: 15.0
""")
    monkeypatch.setenv("STEP2QUANT_DB_URL", "postgresql+psycopg://x/y")
    monkeypatch.setenv("STEP2QUANT_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("STEP2QUANT_SMTP_PORT", "465")
    monkeypatch.setenv("STEP2QUANT_SMTP_USER", "user_from_env")
    monkeypatch.setenv("STEP2QUANT_SMTP_PASS", "pass_from_env")
    monkeypatch.setenv("STEP2QUANT_SMTP_FROM", "bot@example.com")
    monkeypatch.setenv("STEP2QUANT_SMTP_TO", "me@example.com")
    monkeypatch.setenv("STEP2QUANT_SMTP_SUBJECT_TEMPLATE", "Custom — {date} · {count}")

    s = load_settings(settings_file)
    assert s.collector.enabled is True
    assert s.notifier.max_per_digest == 200
    assert s.db_url == "postgresql+psycopg://x/y"
    assert s.fetch.min_delay == 3.0

    assert s.email is not None
    assert s.email.host == "smtp.example.com"
    assert s.email.port == 465
    assert s.email.username == "user_from_env"
    assert s.email.password == "pass_from_env"
    assert s.email.from_addr == "bot@example.com"
    assert s.email.to_addr == "me@example.com"
    assert s.email.subject_template == "Custom — {date} · {count}"


def test_load_settings_email_is_none_when_required_env_missing(tmp_path, monkeypatch):
    """If SMTP_HOST/FROM/TO not all set, email stays None and load doesn't crash."""
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("collector:\n  enabled: true\n")
    # Only DB_URL provided; no SMTP_*
    monkeypatch.setenv("STEP2QUANT_DB_URL", "postgresql+psycopg://x/y")
    monkeypatch.delenv("STEP2QUANT_SMTP_HOST", raising=False)
    monkeypatch.delenv("STEP2QUANT_SMTP_FROM", raising=False)
    monkeypatch.delenv("STEP2QUANT_SMTP_TO", raising=False)

    s = load_settings(settings_file)
    assert s.email is None


def test_load_settings_strips_email_section_from_yaml(tmp_path, monkeypatch):
    """Even if user mistakenly puts email: in yaml, it must be ignored."""
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("""
email:
  host: should-be-ignored.example
  port: 9999
  from_addr: ignored@example
  to_addr: ignored@example
collector:
  enabled: true
""")
    monkeypatch.setenv("STEP2QUANT_SMTP_HOST", "real.smtp.example.com")
    monkeypatch.setenv("STEP2QUANT_SMTP_FROM", "real@example.com")
    monkeypatch.setenv("STEP2QUANT_SMTP_TO", "you@example.com")

    s = load_settings(settings_file)
    assert s.email is not None
    assert s.email.host == "real.smtp.example.com"   # from env, NOT yaml
    assert s.email.port == 587                         # default since SMTP_PORT not set


def test_load_settings_handles_empty_yaml(tmp_path):
    """Empty YAML file should not crash; uses all defaults."""
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("")
    s = load_settings(settings_file)
    assert s.collector.enabled is True       # default
    assert s.notifier.max_per_digest == 200  # default
    assert s.email is None                    # no SMTP_* env vars set


def test_load_settings_propagates_https_proxy_to_fetch(tmp_path, monkeypatch):
    """STEP2QUANT_HTTPS_PROXY env should appear in settings.fetch.https_proxy
    so collector can pass it to FetchClient."""
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("collector:\n  enabled: true\n")
    monkeypatch.setenv("STEP2QUANT_HTTPS_PROXY", "http://127.0.0.1:7890")
    s = load_settings(settings_file)
    assert s.https_proxy == "http://127.0.0.1:7890"
    assert s.fetch.https_proxy == "http://127.0.0.1:7890"


def test_load_settings_rejects_non_mapping_root(tmp_path):
    """YAML with a list/scalar at root should raise ValueError."""
    import pytest
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("- just a list\n- of items")
    with pytest.raises(ValueError, match="mapping at root"):
        load_settings(settings_file)


def test_load_settings_reads_ai_runtime_env(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("""
ai:
  enabled: true
  model: gpt-test
  min_heuristic_score: 6
""")
    monkeypatch.setenv("STEP2QUANT_OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("STEP2QUANT_AI_BASE_URL", "https://api.example.com/v1")

    s = load_settings(settings_file)

    assert s.ai.enabled is True
    assert s.ai.model == "gpt-test"
    assert s.ai.api_key == "sk-test"
    assert s.ai.base_url == "https://api.example.com/v1"


def test_load_settings_ai_model_env_overrides_yaml(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("""
ai:
  enabled: true
  model: yaml-model
""")
    monkeypatch.setenv("STEP2QUANT_AI_MODEL", "env-model")

    s = load_settings(settings_file)

    assert s.ai.model == "env-model"


def test_load_settings_ai_api_style_env_overrides_yaml(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("""
ai:
  enabled: true
  model: yaml-model
  api_style: responses
""")
    monkeypatch.setenv("STEP2QUANT_AI_API_STYLE", "chat_completions")

    s = load_settings(settings_file)

    assert s.ai.api_style == "chat_completions"


def test_load_settings_ai_runtime_env_overrides_yaml(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("""
ai:
  enabled: false
  model: yaml-model
  min_heuristic_score: 3
  max_articles_per_run: 10
""")
    monkeypatch.setenv("STEP2QUANT_AI_ENABLED", "true")
    monkeypatch.setenv("STEP2QUANT_AI_MODEL", "env-model")
    monkeypatch.setenv("STEP2QUANT_AI_MIN_HEURISTIC_SCORE", "7")
    monkeypatch.setenv("STEP2QUANT_AI_MAX_ARTICLES_PER_RUN", "25")

    s = load_settings(settings_file)

    assert s.ai.enabled is True
    assert s.ai.model == "env-model"
    assert s.ai.min_heuristic_score == 7
    assert s.ai.max_articles_per_run == 25
