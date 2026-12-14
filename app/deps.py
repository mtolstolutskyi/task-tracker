from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_session
from app.repositories import (
    AttachmentRepository,
    CommentRepository,
    ProjectRepository,
    TaskRepository,
    UserRepository,
)
from app.services.attachments import AttachmentService
from app.services.projects import ProjectService
from app.services.tasks import TaskService
from app.services.users import UserService
from app.storage import LocalStorage, get_storage


def get_user_service(session: Session = Depends(get_session)) -> UserService:
    return UserService(UserRepository(session))


def get_project_service(
    session: Session = Depends(get_session), storage: LocalStorage = Depends(get_storage)
) -> ProjectService:
    return ProjectService(
        ProjectRepository(session), UserRepository(session), AttachmentRepository(session), storage
    )


def get_task_service(
    session: Session = Depends(get_session), storage: LocalStorage = Depends(get_storage)
) -> TaskService:
    return TaskService(
        TaskRepository(session),
        ProjectRepository(session),
        UserRepository(session),
        CommentRepository(session),
        storage,
    )


def get_attachment_service(
    session: Session = Depends(get_session), storage: LocalStorage = Depends(get_storage)
) -> AttachmentService:
    return AttachmentService(AttachmentRepository(session), TaskRepository(session), storage)
