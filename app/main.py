from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.docs import DESCRIPTION, TAGS
from app.errors import register_error_handlers
from app.jobs import job_queue
from app.routers import attachments, calendar, health, projects, reports, tasks, users


@asynccontextmanager
async def lifespan(_app: FastAPI):
    job_queue.start()
    yield
    job_queue.stop()


app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    contact={"name": "Толстолуцький Михайло, КН-41Ф"},
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)
register_error_handlers(app)
app.include_router(health.router)
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(attachments.router)
app.include_router(reports.router)
app.include_router(calendar.router)
