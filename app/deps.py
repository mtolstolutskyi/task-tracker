from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_session
from app.repositories import UserRepository
from app.services.users import UserService


def get_user_service(session: Session = Depends(get_session)) -> UserService:
    return UserService(UserRepository(session))
