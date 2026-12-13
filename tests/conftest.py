import shutil

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import get_session, get_session_factory
from app.integrations.holidays import HolidayClient, get_holiday_client
from app.main import app
from app.models import User, UserRole
from app.security import hash_password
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


class FakeCalendar:
    def __init__(self):
        self.calls = 0
        self.mode = "ok"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        if self.mode == "timeout":
            raise httpx.ReadTimeout("timed out", request=request)
        if self.mode == "error":
            return httpx.Response(502)
        year = request.url.path.split("/")[-2]
        return httpx.Response(
            200,
            json=[
                {"date": f"{year}-01-01", "name": "New Year's Day", "localName": "Новий Рік"},
                {"date": f"{year}-12-25", "name": "Christmas Day", "localName": "Різдво"},
            ],
        )


@pytest.fixture
def calendar():
    return FakeCalendar()


@pytest.fixture
def holidays(calendar):
    return HolidayClient(
        "https://calendar.test/api/v3", "UA", 1.0, 2, 60, transport=httpx.MockTransport(calendar)
    )


@pytest.fixture
def api(session_factory, storage, holidays, tmp_path, monkeypatch):
    def override():
        with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "report_dir", str(tmp_path / "reports"))
    monkeypatch.setattr(settings, "report_delay_seconds", 0.0)
    monkeypatch.setattr(settings, "bcrypt_rounds", 4)
    app.dependency_overrides[get_session] = override
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_holiday_client] = lambda: holidays
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


ADMIN_EMAIL = "admin@example.com"
PASSWORD = "Secret123"


def login(api, email, password=PASSWORD):
    response = api.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def bearer(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
def admin(session_factory, api):
    with session_factory() as session:
        user = User(
            email=ADMIN_EMAIL,
            full_name="Admin",
            role=UserRole.admin,
            password_hash=hash_password(PASSWORD),
        )
        session.add(user)
        session.commit()
        return user.id


@pytest.fixture
def client(api, admin):
    api.headers.update(bearer(login(api, ADMIN_EMAIL)))
    return api


@pytest.fixture
def owner(client):
    return client.post(
        "/users",
        json={
            "email": "pm@example.com",
            "full_name": "Project Manager",
            "password": PASSWORD,
            "role": "project_manager",
        },
    ).json()


@pytest.fixture
def project(client, owner):
    return client.post("/projects", json={"name": "Demo project", "owner_id": owner["id"]}).json()


@pytest.fixture
def task(client, project):
    return client.post(f"/projects/{project['id']}/tasks", json={"title": "Task with files"}).json()
