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
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def client(engine):
    """FastAPI TestClient with the DB session overridden to the test engine."""
    from fastapi.testclient import TestClient

    from step2quant.knowledge import service as knowledge_service
    from step2quant.web.api import create_app, get_engine, get_session

    seed_session = Session(engine)
    knowledge_service.seed_default_card_types(seed_session)
    seed_session.commit()
    seed_session.close()

    def _override():
        s = Session(engine)
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    app = create_app()
    app.dependency_overrides[get_session] = _override
    app.dependency_overrides[get_engine] = lambda: engine
    return TestClient(app)
