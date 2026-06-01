from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES


from pytest_postgresql import factories

postgresql_proc = factories.postgresql_proc(
    port=None,
    executable="/opt/homebrew/opt/postgresql@18/bin/pg_ctl",
)
postgresql = factories.postgresql("postgresql_proc")
