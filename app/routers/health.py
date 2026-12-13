from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_session

router = APIRouter(tags=["health"])


@router.get("/health", summary="Перевірка стану")
def health(session: Session = Depends(get_session)) -> dict:
    """Виконує `SELECT 1`, тобто перевіряє і застосунок, і підключення до бази."""
    session.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "env": settings.app_env}
