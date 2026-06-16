import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from step2quant.core.models import Base


@pytest.fixture
def engine(postgresql):
    url = (
        f"postgresql+psycopg://{postgresql.info.user}:@"
        f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    )
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def session(engine):
    s = Session(engine)
    from step2quant.knowledge import service

    service.seed_default_card_types(s)
    s.flush()
    try:
        yield s
    finally:
        s.close()
