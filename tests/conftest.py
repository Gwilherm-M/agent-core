import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

import app.models.action  # noqa: F401
import app.models.agent  # noqa: F401
import app.models.experiment  # noqa: F401
from app.db.base import Base
from app.db.session import get_engine, get_db
from app.main import app


@pytest.fixture()
def db_session(tmp_path):
    database_file = tmp_path / "test.db"
    # get_engine applies the SQLite FK pragma, like the production engine.
    engine = get_engine(f"sqlite:///{database_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = TestingSessionLocal()
    yield db
    db.close()
    engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def created_agent(client):
    response = client.post(
        "/api/v1/agents",
        json={"name": "test-agent", "description": "Agent used in tests", "agent_type": "test"},
    )
    assert response.status_code == 201
    return response.json()
