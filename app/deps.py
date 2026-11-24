from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_session
from app.repositories import (
    CommentRepository,
    ProjectRepository,
    TaskRepository,
    UserRepository,
)
from app.services.projects import ProjectService
from app.services.tasks import TaskService
from app.services.users import UserService


def get_user_service(session: Session = Depends(get_session)) -> UserService:
    return UserService(UserRepository(session))


def get_project_service(session: Session = Depends(get_session)) -> ProjectService:
    return ProjectService(ProjectRepository(session), UserRepository(session))


def get_task_service(session: Session = Depends(get_session)) -> TaskService:
    return TaskService(
        TaskRepository(session),
        ProjectRepository(session),
        UserRepository(session),
        CommentRepository(session),
    )
