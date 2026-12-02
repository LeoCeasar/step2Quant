from pathlib import Path

import pytest
from pytest_postgresql import factories

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture(autouse=True)
def _hermetic_research_ai(monkeypatch):
    """Keep tests off the network: research report generation defaults to a real
    LLM client when ``ai.*`` is configured, but a developer's local
    ``config/secrets.env`` must never leak into the test run. Force the default
    factory to see AI disabled so it falls back to ``FakeAIClient`` (matching CI,
    where no key is set). Tests that exercise the real client inject it explicitly
    or override ``load_settings`` themselves."""
    from step2quant.research import generator

    class _AiDisabledSettings:
        tavily_api_key = ""
        fmp_api_key = ""

        class ai:
            enabled = False
            api_key = ""
            model = ""
            base_url = ""
            api_style = "chat_completions"

    monkeypatch.setattr(
        generator, "load_settings", lambda: _AiDisabledSettings(), raising=False
    )


postgresql_proc = factories.postgresql_proc(
    port=None,
    executable="/opt/homebrew/opt/postgresql@18/bin/pg_ctl",
)
postgresql = factories.postgresql("postgresql_proc")
