import base64
import hashlib
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from app.config import settings
from app.errors import AppError


class OAuthError(AppError):
    status_code = 400
    error_type = "oauth-failed"


class OAuthNotConfiguredError(AppError):
    status_code = 503
    error_type = "oauth-not-configured"


@dataclass(frozen=True)
class GitHubProfile:
    id: str
    login: str
    name: str
    email: str | None


def new_state() -> str:
    return secrets.token_urlsafe(32)


def new_verifier() -> str:
    return secrets.token_urlsafe(48)


def challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


class GitHubOAuth:
    def __init__(self, transport: httpx.BaseTransport | None = None):
        self.http = httpx.Client(
            timeout=httpx.Timeout(settings.external_timeout),
            transport=transport,
            headers={"Accept": "application/json", "User-Agent": "task-tracker"},
        )

    def ensure_configured(self) -> None:
        if not settings.github_enabled:
            raise OAuthNotConfiguredError("GitHub login is not configured on this server")

    def authorize_url(self, state: str, verifier: str) -> str:
        query = urlencode(
            {
                "client_id": settings.github_client_id,
                "redirect_uri": settings.github_redirect_uri,
                "scope": "read:user user:email",
                "state": state,
                "code_challenge": challenge(verifier),
                "code_challenge_method": "S256",
                "allow_signup": "false",
            }
        )
        return f"{settings.github_authorize_url}?{query}"

    def exchange_code(self, code: str, verifier: str) -> str:
        data = self._call(
            "POST",
            settings.github_token_url,
            data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret.get_secret_value(),
                "code": code,
                "redirect_uri": settings.github_redirect_uri,
                "code_verifier": verifier,
            },
        )
        token = data.get("access_token") if isinstance(data, dict) else None
        if not token:
            raise OAuthError("GitHub did not accept the authorization code")
        return token

    def profile(self, token: str) -> GitHubProfile:
        auth = {"Authorization": f"Bearer {token}"}
        user = self._call("GET", f"{settings.github_api_url}/user", headers=auth)
        emails = self._call("GET", f"{settings.github_api_url}/user/emails", headers=auth)
        email = next((e["email"] for e in emails if e.get("primary") and e.get("verified")), None)
        if "id" not in user or "login" not in user:
            raise OAuthError("GitHub returned an incomplete profile")
        return GitHubProfile(
            id=str(user["id"]),
            login=user["login"],
            name=user.get("name") or user["login"],
            email=email,
        )

    def _call(self, method: str, url: str, **kwargs):
        try:
            response = self.http.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise OAuthError("GitHub is not reachable, try again later") from exc
        if response.status_code != 200:
            raise OAuthError("GitHub rejected the request")
        try:
            return response.json()
        except ValueError as exc:
            raise OAuthError("GitHub sent an invalid response") from exc


github_oauth = GitHubOAuth()


def get_github_oauth() -> GitHubOAuth:
    return github_oauth
