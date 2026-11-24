from fastapi import FastAPI

from app.config import settings
from app.errors import register_error_handlers
from app.routers import health, projects, tasks, users

app = FastAPI(title=settings.app_name, version="0.2.0")
register_error_handlers(app)
app.include_router(health.router)
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
