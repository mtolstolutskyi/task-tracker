import shutil

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import get_session
from app.main import app
from app.storage import LocalStorage, get_storage


@pytest.fixture(scope="session")
def migrated_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "template.db"
    config = Config("alembic.ini")
    config.attributes["database_url"] = f"sqlite:///{path.as_posix()}"
    command.upgrade(config, "head")
    return path


@pytest.fixture
def engine(migrated_db, tmp_path):
    path = tmp_path / "test_tracker.db"
    shutil.copy(migrated_db, path)
    eng = create_engine(f"sqlite:///{path.as_posix()}", connect_args={"check_same_thread": False})

    @event.listens_for(eng, "connect")
    def _fk(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    yield eng
    eng.dispose()


@pytest.fixture
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path / "uploads")


@pytest.fixture
def client(session_factory, storage):
    def override():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override
    app.dependency_overrides[get_storage] = lambda: storage
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def owner(client):
    return client.post(
        "/users", json={"email": "pm@example.com", "full_name": "Project Manager"}
    ).json()


@pytest.fixture
def project(client, owner):
    return client.post("/projects", json={"name": "Demo project", "owner_id": owner["id"]}).json()


@pytest.fixture
def task(client, project):
    return client.post(f"/projects/{project['id']}/tasks", json={"title": "Task with files"}).json()
