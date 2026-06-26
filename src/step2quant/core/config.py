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
    """Runtime DTO. Always built from env (STEP2QUANT_SMTP_*), never from yaml."""
    host: str
    port: int = 587
    from_addr: str
    to_addr: str
    subject_template: str = "step2Quant Daily — {date} · {count} new"
    username: str = ""
    password: str = ""


class FetchSettings(BaseModel):
    min_delay: float = 3.0
    max_delay: float = 15.0
    request_timeout: float = 30.0
    retry_attempts: int = 3
    https_proxy: str = ""        # populated from env (STEP2QUANT_HTTPS_PROXY)


class AISettings(BaseModel):
    enabled: bool = False
    model: str = ""
    api_key: str = ""
    base_url: str = ""
    api_style: str = "responses"
    min_heuristic_score: int = 5
    batch_mode: bool = True
    max_articles_per_run: int = 50
    # Per-request read timeout (seconds). Research agents send large reasoning
    # prompts that can take minutes; the old 60s default timed every agent out.
    timeout: float = 300.0


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STEP2QUANT_",
        env_file=Path("config/secrets.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Host-exposed Postgres port is 5433 (docker-compose maps 5433:5432); matches
    # config/secrets.env(.example). Docker services override this via STEP2QUANT_DB_URL
    # to reach the in-network `postgres:5432`. Bare fallback must not point at 5432,
    # where an unrelated local Postgres may be running.
    db_url: str = "postgresql+psycopg://step2quant:step2quant_dev@localhost:5433/step2quant"

    # All email fields come from env (config/secrets.env). Yaml has no email section.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = ""
    smtp_to: str = ""
    smtp_subject_template: str = "step2Quant Daily — {date} · {count} new"

    # Proxy for outbound HTTP/HTTPS fetches (e.g. http://127.0.0.1:7890 for Clash)
    https_proxy: str = ""
    openai_api_key: str = ""
    # Research evidence: Tavily web-search API key (enables external web search /
    # filings / IR providers when set). Empty = web search disabled.
    tavily_api_key: str = ""
    # Research evidence: Financial Modeling Prep API key (enables external financial
    # metrics provider when set, requires the report to have a ticker). Empty = off.
    fmp_api_key: str = ""
    ai_base_url: str = ""
    ai_api_style: str = ""
    ai_enabled: bool | None = None
    ai_model: str = ""
    ai_min_heuristic_score: int | None = None
    ai_max_articles_per_run: int | None = None
    ai_timeout: float | None = None

    collector: CollectorSettings = CollectorSettings()
    notifier: NotifierSettings = NotifierSettings()
    fetch: FetchSettings = FetchSettings()
    ai: AISettings = AISettings()

    email: EmailSettings | None = None        # populated by load_settings from smtp_* fields


def load_settings(yaml_path: Path = Path("config/settings.yaml")) -> Settings:
    raw = yaml.safe_load(yaml_path.read_text()) if yaml_path.exists() else {}
    raw = raw or {}  # guard against empty/null YAML
    if not isinstance(raw, dict):
        raise ValueError(f"Expected mapping at root of {yaml_path}, got {type(raw).__name__}")
    # Yaml is not allowed to declare an email section anymore — strip it defensively.
    raw.pop("email", None)
    settings = Settings(**raw)
    # Propagate top-level https_proxy env into fetch.https_proxy so callers can
    # read it from a single place.
    if settings.https_proxy and not settings.fetch.https_proxy:
        settings.fetch.https_proxy = settings.https_proxy
    if settings.openai_api_key and not settings.ai.api_key:
        settings.ai.api_key = settings.openai_api_key
    if settings.ai_base_url and not settings.ai.base_url:
        settings.ai.base_url = settings.ai_base_url
    if settings.ai_api_style:
        settings.ai.api_style = settings.ai_api_style
    if settings.ai_enabled is not None:
        settings.ai.enabled = settings.ai_enabled
    if settings.ai_model:
        settings.ai.model = settings.ai_model
    if settings.ai_min_heuristic_score is not None:
        settings.ai.min_heuristic_score = settings.ai_min_heuristic_score
    if settings.ai_max_articles_per_run is not None:
        settings.ai.max_articles_per_run = settings.ai_max_articles_per_run
    if settings.ai_timeout is not None:
        settings.ai.timeout = settings.ai_timeout
    # Build EmailSettings from env only when the minimum required fields are present.
    if settings.smtp_host and settings.smtp_from and settings.smtp_to:
        settings.email = EmailSettings(
            host=settings.smtp_host,
            port=settings.smtp_port,
            from_addr=settings.smtp_from,
            to_addr=settings.smtp_to,
            subject_template=settings.smtp_subject_template,
            username=settings.smtp_user,
            password=settings.smtp_pass,
        )
    return settings
