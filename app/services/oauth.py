import hmac
from datetime import timedelta

from app.config import settings
from app.integrations.github import GitHubOAuth, OAuthError, new_state, new_verifier
from app.models import OAuthAccount, User, UserRole
from app.repositories import OAuthAccountRepository, UserRepository
from app.schemas import TokenPair
from app.security import decode_token, encode_signed, new_id
from app.services.auth import AuthService

STATE_COOKIE = "oauth_state"


class OAuthService:
    def __init__(
        self,
        github: GitHubOAuth,
        users: UserRepository,
        accounts: OAuthAccountRepository,
        auth: AuthService,
    ):
        self.github = github
        self.users = users
        self.accounts = accounts
        self.auth = auth

    def start(self) -> tuple[str, str]:
        self.github.ensure_configured()
        state, verifier = new_state(), new_verifier()
        cookie = encode_signed(
            {"sub": "github", "type": "oauth_state", "state": state, "verifier": verifier},
            timedelta(minutes=settings.oauth_state_minutes),
        )
        return self.github.authorize_url(state, verifier), cookie

    def finish(self, code: str | None, state: str | None, error: str | None, cookie: str | None):
        self.github.ensure_configured()
        if error:
            raise OAuthError("GitHub login was cancelled or denied")
        if not code or not state or not cookie:
            raise OAuthError("Missing code, state or login cookie, start the login again")
        try:
            saved = decode_token(cookie, "oauth_state")
        except Exception as exc:
            raise OAuthError("Login session expired, start the login again") from exc
        if not hmac.compare_digest(saved["state"], state):
            raise OAuthError("State does not match, possible CSRF attempt")
        token = self.github.exchange_code(code, saved["verifier"])
        profile = self.github.profile(token)
        return self._login(profile)

    def _login(self, profile) -> TokenPair:
        account = self.accounts.find("github", profile.id)
        if account is not None:
            user = account.user
        else:
            user = self.users.get_by_email(profile.email) if profile.email else None
            if user is None:
                if not profile.email:
                    raise OAuthError("GitHub account has no verified email")
                user = self.users.add(
                    User(email=profile.email, full_name=profile.name[:120], role=UserRole.member)
                )
            self.accounts.add(
                OAuthAccount(
                    provider="github",
                    provider_user_id=profile.id,
                    login=profile.login,
                    user_id=user.id,
                )
            )
        return self.auth.issue(user, family=new_id())
