from fastapi import FastAPI

from app.config import settings
from app.docs import DESCRIPTION, TAGS
from app.errors import register_error_handlers
from app.routers import attachments, health, projects, tasks, users

app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    contact={"name": "Толстолуцький Михайло, КН-41Ф"},
)
register_error_handlers(app)
app.include_router(health.router)
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(attachments.router)
