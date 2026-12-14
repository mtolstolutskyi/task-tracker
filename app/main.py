from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.httpsredirect import HTTPSRedirectMiddleware

from app.config import settings
from app.deps import current_user
from app.docs import DESCRIPTION, TAGS, problems
from app.errors import register_error_handlers
from app.jobs import job_queue
from app.middleware import BodySizeLimitMiddleware, JWTAuthMiddleware, SecurityHeadersMiddleware
from app.routers import attachments, auth, calendar, health, projects, reports, tasks, users


@asynccontextmanager
async def lifespan(_app: FastAPI):
    job_queue.start()
    yield
    job_queue.stop()


app = FastAPI(
    title=settings.app_name,
    version="0.7.0",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    contact={"name": "Толстолуцький Михайло, КН-41Ф"},
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)
register_error_handlers(app)
app.add_middleware(JWTAuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Location", "Content-Disposition"],
    max_age=600,
)
app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)
app.add_middleware(SecurityHeadersMiddleware)
if settings.force_https:
    app.add_middleware(HTTPSRedirectMiddleware)
app.include_router(health.router)
app.include_router(auth.router)

protected = {"dependencies": [Depends(current_user)], "responses": problems(401)}
for module in (users, projects, tasks, attachments, reports, calendar):
    app.include_router(module.router, **protected)
