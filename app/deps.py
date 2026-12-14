from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_session
from app.errors import ForbiddenError, UnauthorizedError
from app.integrations.github import GitHubOAuth, get_github_oauth
from app.models import User, UserRole
from app.repositories import (
    AttachmentRepository,
    CommentRepository,
    OAuthAccountRepository,
    ProjectRepository,
    RefreshTokenRepository,
    TaskRepository,
    UserRepository,
)
from app.services.attachments import AttachmentService
from app.services.auth import AuthService
from app.services.oauth import OAuthService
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


bearer = HTTPBearer(auto_error=False, description="Access-токен з POST /auth/login")


def get_auth_service(session: Session = Depends(get_session)) -> AuthService:
    return AuthService(UserRepository(session), RefreshTokenRepository(session))


def get_oauth_service(
    session: Session = Depends(get_session),
    github: GitHubOAuth = Depends(get_github_oauth),
    auth: AuthService = Depends(get_auth_service),
) -> OAuthService:
    return OAuthService(github, UserRepository(session), OAuthAccountRepository(session), auth)


def get_claims(
    request: Request, _credentials: HTTPAuthorizationCredentials | None = Depends(bearer)
) -> dict:
    claims = getattr(request.state, "claims", None)
    if claims is None:
        raise UnauthorizedError("Authentication required")
    return claims


def current_user(
    claims: dict = Depends(get_claims), service: AuthService = Depends(get_auth_service)
) -> User:
    return service.authenticate(claims)


def require_roles(*roles: UserRole):
    def dependency(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise ForbiddenError(f"This action requires role: {', '.join(roles)}")
        return user

    return dependency
