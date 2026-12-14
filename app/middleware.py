from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.config import settings
from app.errors import RequestTooLargeError, UnauthorizedError, problem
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
    "/auth/github/login",
    "/auth/github/callback",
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


DOCS_PATHS = ("/docs", "/redoc")
API_CSP = "default-src 'none'; frame-ancestors 'none'"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        headers = response.headers
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        headers["Referrer-Policy"] = "no-referrer"
        headers["Cross-Origin-Opener-Policy"] = "same-origin"
        if not request.url.path.startswith(DOCS_PATHS):
            headers["Content-Security-Policy"] = API_CSP
        if request.url.path.startswith("/auth/"):
            headers["Cache-Control"] = "no-store"
        if request.url.scheme == "https" or settings.force_https:
            headers["Strict-Transport-Security"] = f"max-age={settings.hsts_seconds}"
        return response


class BodySizeLimitMiddleware:
    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > self.max_bytes:
            error = RequestTooLargeError(self.message)
            response = problem(request, error.status_code, error.error_type, error.detail)
            return await response(scope, receive, send)
        received = 0
        exceeded = False
        answered = False

        async def limited_receive():
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    exceeded = True
                    raise RequestTooLargeError(self.message)
            return message

        async def reply_too_large():
            nonlocal answered
            if not answered:
                answered = True
                error = RequestTooLargeError(self.message)
                response = problem(request, error.status_code, error.error_type, error.detail)
                await response(scope, receive, send)

        async def guarded_send(message):
            if exceeded:
                await reply_too_large()
                return
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except Exception:
            if not exceeded:
                raise
            await reply_too_large()

    @property
    def message(self) -> str:
        return f"Request body is larger than {self.max_bytes // (1024 * 1024)} MB"
