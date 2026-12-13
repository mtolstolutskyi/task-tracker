from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from app.config import settings
from app.deps import current_user
from app.docs import DESCRIPTION, TAGS, problems
from app.errors import register_error_handlers
from app.jobs import job_queue
from app.middleware import JWTAuthMiddleware
from app.routers import attachments, auth, calendar, health, projects, reports, tasks, users


@asynccontextmanager
async def lifespan(_app: FastAPI):
    job_queue.start()
    yield
    job_queue.stop()


app = FastAPI(
    title=settings.app_name,
    version="0.5.0",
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
app.include_router(health.router)
app.include_router(auth.router)

protected = {"dependencies": [Depends(current_user)], "responses": problems(401)}
for module in (users, projects, tasks, attachments, reports, calendar):
    app.include_router(module.router, **protected)
