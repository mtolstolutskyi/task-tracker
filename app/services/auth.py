from datetime import UTC

from app.config import settings
from app.errors import UnauthorizedError
from app.models import RefreshToken, User, UserRole
from app.repositories import RefreshTokenRepository, UserRepository
from app.schemas import RegisterRequest, TokenPair
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    new_id,
    now,
    verify_password,
)
from app.services.users import UserService


def naive(value):
    return value.astimezone(UTC).replace(tzinfo=None)


class AuthService:
    def __init__(self, users: UserRepository, tokens: RefreshTokenRepository):
        self.users = users
        self.tokens = tokens

    def register(self, data: RegisterRequest) -> User:
        UserService(self.users).ensure_email_free(data.email)
        user = User(
            email=data.email,
            full_name=data.full_name,
            role=UserRole.member,
            password_hash=hash_password(data.password),
        )
        return self.users.add(user)

    def login(self, email: str, password: str) -> TokenPair:
        user = self.users.get_by_email(email)
        if not verify_password(password, user.password_hash if user else None):
            raise UnauthorizedError("Invalid email or password")
        return self.issue(user, family=new_id())

    def issue(self, user: User, family: str) -> TokenPair:
        jti = new_id()
        refresh, refresh_expires = create_refresh_token(user.id, jti)
        self.tokens.add(
            RefreshToken(jti=jti, family=family, user_id=user.id, expires_at=naive(refresh_expires))
        )
        access, _ = create_access_token(user.id, user.role, jti)
        return TokenPair(
            access_token=access,
            refresh_token=refresh,
            expires_in=settings.access_token_minutes * 60,
        )

    def refresh(self, refresh_token: str) -> TokenPair:
        claims = decode_token(refresh_token, "refresh")
        row = self.tokens.get(claims["jti"])
        if row is None or str(row.user_id) != claims["sub"]:
            raise UnauthorizedError("Refresh token is unknown")
        if row.revoked_at is not None:
            if row.replaced_by is not None:
                self.tokens.revoke_family(row.family, naive(now()))
                raise UnauthorizedError("Refresh token was already used, session is closed")
            raise UnauthorizedError("Refresh token has been revoked")
        user = self.users.get(row.user_id)
        if user is None:
            raise UnauthorizedError("User no longer exists")
        pair = self.issue(user, family=row.family)
        row.revoked_at = naive(now())
        row.replaced_by = decode_token(pair.refresh_token, "refresh")["jti"]
        self.tokens.save(row)
        return pair

    def logout(self, claims: dict) -> None:
        row = self.tokens.get(claims["sid"])
        if row is not None:
            self.tokens.revoke_family(row.family, naive(now()))

    def authenticate(self, claims: dict) -> User:
        row = self.tokens.get(claims.get("sid", ""))
        if row is None or row.revoked_at is not None:
            raise UnauthorizedError("Session has ended, log in again")
        user = self.users.get(int(claims["sub"]))
        if user is None:
            raise UnauthorizedError("User no longer exists")
        return user
