from pathlib import Path

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class CollectorSettings(BaseModel):
    enabled: bool = True
    max_per_source_per_run: int = 30
    global_concurrency: int = 4


class NotifierSettings(BaseModel):
    enabled: bool = True
    max_per_digest: int = 200
    empty_digest_policy: str = "skip"          # 'skip' | 'send'
    failure_digest_policy: str = "include"
    group_by: str = "source"
    alert_threshold: int = 3                    # consecutive_failures triggering [ALERT]


class EmailSettings(BaseModel):
    host: str
    port: int = 587
    from_addr: str
    to_addr: str
    subject_template: str = "step2Quant Daily — {date} · {count} new"
    username: str = ""                          # populated from env
    password: str = ""                          # populated from env


class FetchSettings(BaseModel):
    min_delay: float = 3.0
    max_delay: float = 15.0
    request_timeout: float = 30.0
    retry_attempts: int = 3


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STEP2QUANT_",
        env_file=Path("config/secrets.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_url: str = "postgresql+psycopg://step2quant:step2quant_dev@localhost:5432/step2quant"
    smtp_user: str = ""
    smtp_pass: str = ""

    collector: CollectorSettings = CollectorSettings()
    notifier: NotifierSettings = NotifierSettings()
    email: EmailSettings | None = None
    fetch: FetchSettings = FetchSettings()


def load_settings(yaml_path: Path = Path("config/settings.yaml")) -> Settings:
    raw = yaml.safe_load(yaml_path.read_text()) if yaml_path.exists() else {}
    raw = raw or {}  # guard against empty/null YAML
    if not isinstance(raw, dict):
        raise ValueError(f"Expected mapping at root of {yaml_path}, got {type(raw).__name__}")
    settings = Settings(**raw)
    if settings.email is not None:
        settings.email.username = settings.smtp_user
        settings.email.password = settings.smtp_pass
    return settings
