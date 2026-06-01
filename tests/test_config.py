from step2quant.core.config import load_settings


def test_load_settings_merges_yaml_and_env(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("""
collector:
  enabled: true
  max_per_source_per_run: 30
notifier:
  enabled: true
  max_per_digest: 200
  empty_digest_policy: skip
email:
  host: smtp.example.com
  port: 587
  from_addr: bot@example.com
  to_addr: me@example.com
fetch:
  min_delay: 3.0
  max_delay: 15.0
""")
    monkeypatch.setenv("STEP2QUANT_SMTP_USER", "user_from_env")
    monkeypatch.setenv("STEP2QUANT_SMTP_PASS", "pass_from_env")
    monkeypatch.setenv("STEP2QUANT_DB_URL", "postgresql+psycopg://x/y")

    s = load_settings(settings_file)
    assert s.collector.enabled is True
    assert s.notifier.max_per_digest == 200
    assert s.email.host == "smtp.example.com"
    assert s.email.username == "user_from_env"     # from env
    assert s.email.password == "pass_from_env"
    assert s.db_url == "postgresql+psycopg://x/y"
    assert s.fetch.min_delay == 3.0


def test_load_settings_handles_empty_yaml(tmp_path):
    """Empty YAML file should not crash; uses all defaults."""
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("")
    s = load_settings(settings_file)
    assert s.collector.enabled is True       # default
    assert s.notifier.max_per_digest == 200  # default
    assert s.email is None


def test_load_settings_rejects_non_mapping_root(tmp_path):
    """YAML with a list/scalar at root should raise ValueError."""
    import pytest
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("- just a list\n- of items")
    with pytest.raises(ValueError, match="mapping at root"):
        load_settings(settings_file)
