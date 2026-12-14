from datetime import timedelta

from sqlalchemy import select

from app.config import settings
from app.models import RefreshToken, User
from app.security import create_access_token, now
from tests.conftest import ADMIN_EMAIL, PASSWORD, bearer, login


def register(api, email="new@example.com", password=PASSWORD):
    return api.post(
        "/auth/register", json={"email": email, "full_name": "New User", "password": password}
    )


def test_register_stores_only_hash(api, db):
    response = register(api)
    assert response.status_code == 201
    assert response.json()["role"] == "member"
    assert "password" not in response.text
    user = db.scalar(select(User).where(User.email == "new@example.com"))
    assert user.password_hash.startswith("$2b$")
    assert PASSWORD not in user.password_hash


def test_register_validation(api):
    register(api)
    assert register(api).status_code == 409
    weak = register(api, "weak@example.com", "12345678")
    assert weak.status_code == 422
    assert weak.json()["errors"][0]["field"] == "password"


def test_login_errors_look_the_same(api, admin):
    wrong = api.post("/auth/login", json={"email": ADMIN_EMAIL, "password": "Wrong1234"})
    unknown = api.post("/auth/login", json={"email": "ghost@example.com", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"] == "Invalid email or password"
    assert wrong.headers["www-authenticate"] == "Bearer"


def test_protected_endpoints_need_token(api, admin):
    assert api.get("/health").status_code == 200
    missing = api.get("/projects")
    assert missing.status_code == 401
    assert missing.json()["detail"] == "Authentication required"
    assert missing.headers["content-type"] == "application/problem+json"
    garbage = api.get("/projects", headers={"Authorization": "Bearer abc.def.ghi"})
    assert garbage.json()["detail"] == "Token is invalid"
    basic = api.get("/projects", headers={"Authorization": "Basic YWRtaW46YWRtaW4="})
    assert basic.status_code == 401


def test_expired_and_wrong_type_tokens(api, admin, monkeypatch):
    tokens = login(api, ADMIN_EMAIL)
    refresh_as_access = api.get(
        "/auth/me", headers=bearer({"access_token": tokens["refresh_token"]})
    )
    assert refresh_as_access.json()["detail"] == "Expected access token"

    monkeypatch.setattr(settings, "access_token_minutes", -1)
    expired, _ = create_access_token(admin, "admin", "sid")
    response = api.get("/auth/me", headers=bearer({"access_token": expired}))
    assert response.status_code == 401
    assert response.json()["detail"] == "Token has expired"


def test_token_signed_with_other_key(api, admin, monkeypatch):
    tokens = login(api, ADMIN_EMAIL)
    monkeypatch.setattr(settings, "jwt_secret", type(settings.jwt_secret)("x" * 40))
    assert api.get("/auth/me", headers=bearer(tokens)).json()["detail"] == "Token is invalid"


def test_me(api, admin):
    me = api.get("/auth/me", headers=bearer(login(api, ADMIN_EMAIL))).json()
    assert me["email"] == ADMIN_EMAIL and me["role"] == "admin"


def test_full_cycle_login_refresh_logout(api, admin, db):
    first = login(api, ADMIN_EMAIL)
    assert first["token_type"] == "bearer"
    assert first["expires_in"] == settings.access_token_minutes * 60

    second = api.post("/auth/refresh", json={"refresh_token": first["refresh_token"]}).json()
    assert second["refresh_token"] != first["refresh_token"]
    assert api.get("/auth/me", headers=bearer(second)).status_code == 200
    assert api.get("/auth/me", headers=bearer(first)).status_code == 401

    assert api.post("/auth/logout", headers=bearer(second)).status_code == 204
    after = api.get("/auth/me", headers=bearer(second))
    assert after.status_code == 401
    assert after.json()["detail"] == "Session has ended, log in again"
    again = api.post("/auth/refresh", json={"refresh_token": second["refresh_token"]})
    assert again.json()["detail"] == "Refresh token has been revoked"
    rows = db.scalars(select(RefreshToken)).all()
    assert len(rows) == 2 and all(r.revoked_at is not None for r in rows)


def test_refresh_token_reuse_closes_session(api, admin):
    first = login(api, ADMIN_EMAIL)
    second = api.post("/auth/refresh", json={"refresh_token": first["refresh_token"]}).json()
    reuse = api.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert reuse.status_code == 401
    assert "already used" in reuse.json()["detail"]
    assert api.get("/auth/me", headers=bearer(second)).status_code == 401


def test_other_sessions_stay_active(api, admin):
    laptop = login(api, ADMIN_EMAIL)
    phone = login(api, ADMIN_EMAIL)
    api.post("/auth/logout", headers=bearer(laptop))
    assert api.get("/auth/me", headers=bearer(phone)).status_code == 200


def test_comment_author_comes_from_token(api, admin, session_factory):
    register(api, "member@example.com")
    member = login(api, "member@example.com")
    admin_headers = bearer(login(api, ADMIN_EMAIL))
    project = api.post(
        "/projects", json={"name": "Auth project", "owner_id": admin}, headers=admin_headers
    ).json()
    task = api.post(
        f"/projects/{project['id']}/tasks", json={"title": "Check author"}, headers=admin_headers
    ).json()
    comment = api.post(
        f"/tasks/{task['id']}/comments",
        json={"body": "Mine", "author_id": admin},
        headers=bearer(member),
    ).json()
    assert comment["author"]["email"] == "member@example.com"


def test_refresh_expiry_is_stored(api, admin, db):
    login(api, ADMIN_EMAIL)
    row = db.scalar(select(RefreshToken))
    delta = row.expires_at - now().replace(tzinfo=None)
    assert (
        timedelta(days=settings.refresh_token_days - 1)
        < delta
        <= timedelta(days=settings.refresh_token_days)
    )
