import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, db_session
from app.main import app, limits


@pytest.fixture
def client():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    def override():
        with factory() as db:
            yield db
    app.dependency_overrides[db_session] = override
    limits.clear()
    with TestClient(app) as c:
        c.factory = factory
        yield c
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def workspace(client):
    result = client.post('/v1/auth/register', json={'email': 'engineer@example.com', 'password': 'test-passphrase-123'})
    assert result.status_code == 201
    project = client.post('/v1/projects', json={'name': 'test-project'}).json()
    key = client.post('/v1/api-keys', json={'project_id': project['id'], 'name': 'test'}).json()
    return project['id'], key
