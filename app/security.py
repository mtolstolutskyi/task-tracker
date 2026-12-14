import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import settings
from app.errors import UnauthorizedError

DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt()).decode()


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds)
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    ok = bcrypt.checkpw(password.encode(), (password_hash or DUMMY_HASH).encode())
    return ok and password_hash is not None


def now() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid.uuid4())


def _encode(claims: dict, lifetime: timedelta) -> tuple[str, datetime]:
    issued = now()
    expires = issued + lifetime
    payload = {
        **claims,
        "iss": settings.jwt_issuer,
        "iat": issued,
        "exp": expires,
        "jti": claims.get("jti") or new_id(),
    }
    token = jwt.encode(
        payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm
    )
    return token, expires


def encode_signed(claims: dict, lifetime: timedelta) -> str:
    return _encode(claims, lifetime)[0]


def create_access_token(user_id: int, role: str, session_id: str) -> tuple[str, datetime]:
    claims = {"sub": str(user_id), "role": role, "sid": session_id, "type": "access"}
    return _encode(claims, timedelta(minutes=settings.access_token_minutes))


def create_refresh_token(user_id: int, jti: str) -> tuple[str, datetime]:
    claims = {"sub": str(user_id), "jti": jti, "type": "refresh"}
    return _encode(claims, timedelta(days=settings.refresh_token_days))


def _decode_with_keys(token: str, **options) -> dict:
    keys = settings.jwt_keys
    for index, key in enumerate(keys):
        try:
            return jwt.decode(token, key, algorithms=[settings.jwt_algorithm], **options)
        except jwt.InvalidSignatureError:
            if index == len(keys) - 1:
                raise
    raise jwt.InvalidTokenError("no keys")


def decode_token(token: str, expected_type: str) -> dict:
    try:
        claims = _decode_with_keys(
            token,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "sub", "jti", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Token is invalid") from exc
    if claims.get("type") != expected_type:
        raise UnauthorizedError(f"Expected {expected_type} token")
    return claims
