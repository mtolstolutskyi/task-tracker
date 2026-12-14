import base64
import hashlib
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select

from app.config import settings
from app.integrations.github import GitHubOAuth, get_github_oauth
from app.main import app
from app.models import OAuthAccount, User
from tests.conftest import PASSWORD, bearer


class FakeGitHub:
    def __init__(self):
        self.challenge = None
        self.email = {"email": "misha@example.com", "primary": True, "verified": True}
        self.down = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("no route", request=request)
        if request.url.path == "/login/oauth/access_token":
            form = parse_qs(request.content.decode())
            verifier = form["code_verifier"][0].encode()
            digest = base64.urlsafe_b64encode(hashlib.sha256(verifier).digest()).rstrip(b"=")
            ok = (
                form["client_secret"] == ["gh-secret"]
                and form["code"] == ["good-code"]
                and digest.decode() == self.challenge
            )
            if not ok:
                return httpx.Response(200, json={"error": "bad_verification_code"})
            return httpx.Response(200, json={"access_token": "gho_test", "token_type": "bearer"})
        if request.headers.get("authorization") != "Bearer gho_test":
            return httpx.Response(401)
        if request.url.path == "/user":
            return httpx.Response(
                200, json={"id": 4242, "login": "misha-dev", "name": "Misha Dev", "email": None}
            )
        if request.url.path == "/user/emails":
            return httpx.Response(200, json=[self.email])
        return httpx.Response(404)


@pytest.fixture
def github(monkeypatch):
    fake = FakeGitHub()
    monkeypatch.setattr(settings, "github_client_id", "gh-client")
    monkeypatch.setattr(settings, "github_client_secret", SecretStr("gh-secret"))
    monkeypatch.setattr(
        settings, "github_token_url", "https://github.test/login/oauth/access_token"
    )
    monkeypatch.setattr(settings, "github_api_url", "https://api.github.test")
    app.dependency_overrides[get_github_oauth] = lambda: GitHubOAuth(httpx.MockTransport(fake))
    return fake


def start_login(api, github):
    response = api.get("/auth/github/login", follow_redirects=False)
    assert response.status_code == 302
    query = parse_qs(urlparse(response.headers["location"]).query)
    github.challenge = query["code_challenge"][0]
    return response, query["state"][0]


def callback(api, **params):
    return api.get("/auth/github/callback", params=params)


def test_not_configured(api):
    response = api.get("/auth/github/login", follow_redirects=False)
    assert response.status_code == 503
    assert response.json()["type"] == "/problems/oauth-not-configured"


def test_redirect_to_github(api, github):
    response, state = start_login(api, github)
    location = response.headers["location"]
    assert location.startswith("https://github.com/login/oauth/authorize?")
    query = parse_qs(urlparse(location).query)
    assert query["client_id"] == ["gh-client"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["redirect_uri"] == [settings.github_redirect_uri]
    assert len(state) >= 40
    cookie = response.headers["set-cookie"]
    assert "oauth_state=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert cookie.split(";")[0].removeprefix("oauth_state=").count(".") == 2


def test_full_github_login_creates_user(api, github, db):
    _, state = start_login(api, github)
    response = callback(api, code="good-code", state=state)
    assert response.status_code == 200, response.text
    tokens = response.json()
    me = api.get("/auth/me", headers=bearer(tokens)).json()
    assert me["email"] == "misha@example.com"
    assert me["full_name"] == "Misha Dev" and me["role"] == "member"
    account = db.scalar(select(OAuthAccount))
    assert account.login == "misha-dev" and account.provider_user_id == "4242"
    assert db.get(User, me["id"]).password_hash is None
    assert "oauth_state=" in response.headers["set-cookie"]

    _, state = start_login(api, github)
    again = callback(api, code="good-code", state=state).json()
    assert api.get("/auth/me", headers=bearer(again)).json()["id"] == me["id"]
    assert len(db.scalars(select(User)).all()) == 1

    password_login = api.post(
        "/auth/login", json={"email": "misha@example.com", "password": PASSWORD}
    )
    assert password_login.status_code == 401


def test_existing_user_is_linked_by_verified_email(client, github, db):
    created = client.post(
        "/users",
        json={"email": "misha@example.com", "full_name": "Михайло", "password": PASSWORD},
    ).json()
    _, state = start_login(client, github)
    tokens = callback(client, code="good-code", state=state).json()
    me = client.get("/auth/me", headers=bearer(tokens)).json()
    assert me["id"] == created["id"] and me["full_name"] == "Михайло"


def test_state_and_code_are_checked(api, github):
    start_login(api, github)
    wrong_state = callback(api, code="good-code", state="forged")
    assert wrong_state.status_code == 400
    assert "CSRF" in wrong_state.json()["detail"]

    _, state = start_login(api, github)
    bad_code = callback(api, code="stolen-code", state=state)
    assert bad_code.status_code == 400
    assert bad_code.json()["type"] == "/problems/oauth-failed"

    denied = callback(api, error="access_denied", state=state)
    assert denied.json()["detail"] == "GitHub login was cancelled or denied"


def test_callback_without_cookie(api, github):
    _, state = start_login(api, github)
    api.cookies.clear()
    response = callback(api, code="good-code", state=state)
    assert response.status_code == 400
    assert "start the login again" in response.json()["detail"]


def test_pkce_verifier_must_match(api, github):
    _, state = start_login(api, github)
    github.challenge = "something-else"
    assert callback(api, code="good-code", state=state).status_code == 400


def test_github_without_verified_email(api, github):
    github.email = {"email": "x@example.com", "primary": True, "verified": False}
    _, state = start_login(api, github)
    response = callback(api, code="good-code", state=state)
    assert response.status_code == 400
    assert "verified email" in response.json()["detail"]


def test_github_unreachable(api, github):
    _, state = start_login(api, github)
    github.down = True
    response = callback(api, code="good-code", state=state)
    assert response.status_code == 400
    assert response.json()["detail"] == "GitHub is not reachable, try again later"
    assert "no route" not in response.text
