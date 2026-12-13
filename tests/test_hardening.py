import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.config import DEV_JWT_SECRET, Settings, settings
from app.main import app
from app.security import create_access_token
from app.services.users import UserService
from tests.conftest import ADMIN_EMAIL, PASSWORD, bearer, login


def test_mass_assignment_is_rejected(api, client, task):
    register = api.post(
        "/auth/register",
        json={"email": "x@example.com", "full_name": "Xx", "password": PASSWORD, "role": "admin"},
    )
    assert register.status_code == 422
    assert register.json()["errors"] == [
        {"field": "role", "message": "Extra inputs are not permitted"}
    ]
    moved = client.patch(f"/tasks/{task['id']}", json={"title": "Moved", "project_id": 999})
    assert moved.status_code == 422
    comment = client.post(f"/tasks/{task['id']}/comments", json={"body": "Hi", "author_id": 5})
    assert comment.status_code == 422
    hidden = client.patch("/users/1", json={"password_hash": "x"})
    assert hidden.status_code == 422


def test_request_size_limit(api, admin):
    big = b'{"email": "' + b"a" * (settings.max_request_bytes + 10) + b'"}'
    response = api.post("/auth/login", content=big, headers={"Content-Type": "application/json"})
    assert response.status_code == 413
    assert response.json()["type"] == "/problems/request-too-large"


def test_request_size_limit_without_content_length(api, admin):
    chunk = b"a" * (1024 * 1024)

    def body():
        yield b'{"email": "'
        for _ in range(settings.max_request_mb + 1):
            yield chunk
        yield b'"}'

    response = api.post("/auth/login", content=body(), headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_internal_errors_do_not_leak(api, client, monkeypatch, caplog):
    def broken(*args, **kwargs):
        raise RuntimeError("database file C:/secret/tracker.db is locked")

    monkeypatch.setattr(UserService, "list_users", broken)
    with TestClient(app, raise_server_exceptions=False) as raw:
        response = raw.get("/users", headers={"Authorization": client.headers["authorization"]})
    assert response.status_code == 500
    body = response.json()
    assert body["detail"] == "Unexpected server error. Tell support the error id."
    assert len(body["error_id"]) == 12
    assert "secret" not in response.text and "Traceback" not in response.text
    assert body["error_id"] in caplog.text


def test_jwt_secret_rotation(api, admin, monkeypatch):
    old = "old-secret-" + "o" * 30
    new = "new-secret-" + "n" * 30
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(old))
    tokens = login(api, ADMIN_EMAIL)

    monkeypatch.setattr(settings, "jwt_secret", SecretStr(new))
    monkeypatch.setattr(settings, "jwt_secret_previous", SecretStr(old))
    assert api.get("/auth/me", headers=bearer(tokens)).status_code == 200
    fresh, _ = create_access_token(admin, "admin", "sid")
    assert jwt.get_unverified_header(fresh)["alg"] == "HS256"
    jwt.decode(
        fresh, new, algorithms=["HS256"], options={"verify_aud": False}, issuer="task-tracker"
    )

    monkeypatch.setattr(settings, "jwt_secret_previous", None)
    assert api.get("/auth/me", headers=bearer(tokens)).status_code == 401


def test_none_algorithm_is_rejected(api, admin):
    forged = jwt.encode(
        {"sub": str(admin), "type": "access", "sid": "x", "jti": "x", "iat": 1, "exp": 9999999999},
        key=None,
        algorithm="none",
    )
    assert api.get("/auth/me", headers=bearer({"access_token": forged})).status_code == 401


def test_prod_requires_real_secrets():
    with pytest.raises(ValidationError):
        Settings(app_env="prod", jwt_secret=DEV_JWT_SECRET)
    with pytest.raises(ValidationError):
        Settings(app_env="prod", jwt_secret="p" * 40, cors_origins="*")
    with pytest.raises(ValidationError):
        Settings(jwt_secret="short")
    ok = Settings(app_env="prod", jwt_secret="p" * 40, github_client_secret="gh-very-secret")
    assert "gh-very-secret" not in repr(ok) and "p" * 40 not in repr(ok)
