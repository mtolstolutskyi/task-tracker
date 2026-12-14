from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.errors import UnauthorizedError, problem
from app.security import decode_token

PUBLIC_PATHS = {
    "/health",
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
    "/openapi.json",
    "/auth/register",
    "/auth/login",
    "/auth/refresh",
}


def is_public(request: Request) -> bool:
    return request.method == "OPTIONS" or request.url.path in PUBLIC_PATHS


class JWTAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request.state.claims = None
        if is_public(request):
            return await call_next(request)
        try:
            request.state.claims = decode_token(bearer_token(request), "access")
        except UnauthorizedError as exc:
            return problem(request, exc.status_code, exc.error_type, exc.detail, exc.headers)
        return await call_next(request)


def bearer_token(request: Request) -> str:
    header = request.headers.get("authorization")
    if not header:
        raise UnauthorizedError("Authentication required")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise UnauthorizedError("Authorization header must be 'Bearer <token>'")
    return token.strip()
