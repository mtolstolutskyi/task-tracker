import logging
import uuid
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_JSON = "application/problem+json"
logger = logging.getLogger("app.errors")


class AppError(Exception):
    status_code = 400
    error_type = "bad-request"
    headers: dict[str, str] | None = None

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class UnauthorizedError(AppError):
    status_code = 401
    error_type = "unauthorized"
    headers = {"WWW-Authenticate": "Bearer"}


class ForbiddenError(AppError):
    status_code = 403
    error_type = "forbidden"


class RequestTooLargeError(AppError):
    status_code = 413
    error_type = "request-too-large"


class NotFoundError(AppError):
    status_code = 404
    error_type = "not-found"


class ConflictError(AppError):
    status_code = 409
    error_type = "conflict"


class UnprocessableError(AppError):
    status_code = 422
    error_type = "unprocessable"


def problem(
    request: Request,
    status: int,
    error_type: str,
    detail: str,
    headers: dict[str, str] | None = None,
    **extra,
) -> JSONResponse:
    body = {
        "type": f"/problems/{error_type}",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "detail": detail,
        "instance": request.url.path,
        **extra,
    }
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON, headers=headers)


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return problem(request, exc.status_code, exc.error_type, exc.detail, exc.headers)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {
            "field": ".".join(str(p) for p in err["loc"] if p != "body"),
            "message": err["msg"],
        }
        for err in exc.errors()
    ]
    return problem(request, 422, "validation-error", "Request data is invalid", errors=errors)


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    error_type = HTTPStatus(exc.status_code).phrase.lower().replace(" ", "-")
    headers = getattr(exc, "headers", None)
    return problem(request, exc.status_code, error_type, str(exc.detail), headers)


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    error_id = uuid.uuid4().hex[:12]
    logger.error(
        "Unhandled error %s on %s %s",
        error_id,
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return problem(
        request,
        500,
        "internal-error",
        "Unexpected server error. Tell support the error id.",
        error_id=error_id,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
