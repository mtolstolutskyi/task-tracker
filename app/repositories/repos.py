from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import case, exists, or_, select, update
from sqlalchemy.orm import joinedload, selectinload

from app.models import (
    Attachment,
    Comment,
    OAuthAccount,
    Project,
    RefreshToken,
    Task,
    TaskPriority,
    TaskStatus,
    User,
    UserRole,
)
from app.pagination import PageParams
from app.repositories.base import BaseRepository
from app.sorting import apply_sort


@dataclass
class UserFilter:
    role: UserRole | None = None
    q: str | None = None


@dataclass
class ProjectFilter:
    owner_id: int | None = None
    q: str | None = None


@dataclass
class TaskFilter:
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assignee_id: int | None = None
    q: str | None = None
    due_before: date | None = None


PRIORITY_ORDER = case(
    {TaskPriority.low: 1, TaskPriority.medium: 2, TaskPriority.high: 3},
    value=Task.priority,
)


class UserRepository(BaseRepository[User]):
    model = User
    sort_fields = {"id": User.id, "full_name": User.full_name, "created_at": User.created_at}

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email))

    def search(
        self, flt: UserFilter, params: PageParams, sort: str | None
    ) -> tuple[list[User], int]:
        stmt = select(User)
        if flt.role:
            stmt = stmt.where(User.role == flt.role)
        if flt.q:
            stmt = stmt.where(
                or_(
                    User.full_name.icontains(flt.q, autoescape=True),
                    User.email.icontains(flt.q, autoescape=True),
                )
            )
        return self.paginate(apply_sort(stmt, sort, self.sort_fields, User.id), params)

    def has_dependencies(self, user_id: int) -> bool:
        owns = exists().where(Project.owner_id == user_id)
        wrote = exists().where(Comment.author_id == user_id)
        return bool(self.session.scalar(select(or_(owns, wrote))))


class ProjectRepository(BaseRepository[Project]):
    model = Project
    sort_fields = {
        "id": Project.id,
        "name": Project.name,
        "created_at": Project.created_at,
        "tasks_count": Project.tasks_count,
    }

    def search(
        self, flt: ProjectFilter, params: PageParams, sort: str | None
    ) -> tuple[list[Project], int]:
        stmt = select(Project).options(joinedload(Project.owner))
        if flt.owner_id:
            stmt = stmt.where(Project.owner_id == flt.owner_id)
        if flt.q:
            stmt = stmt.where(Project.name.icontains(flt.q, autoescape=True))
        return self.paginate(apply_sort(stmt, sort, self.sort_fields, Project.id), params)

    def get_detail(self, project_id: int) -> Project | None:
        stmt = (
            select(Project)
            .where(Project.id == project_id)
            .options(
                joinedload(Project.owner),
                selectinload(Project.tasks).joinedload(Task.assignee),
            )
        )
        return self.session.scalar(stmt)


class TaskRepository(BaseRepository[Task]):
    model = Task
    sort_fields = {
        "id": Task.id,
        "title": Task.title,
        "status": Task.status,
        "priority": PRIORITY_ORDER,
        "due_date": Task.due_date,
        "created_at": Task.created_at,
    }

    def search(
        self, project_id: int, flt: TaskFilter, params: PageParams, sort: str | None
    ) -> tuple[list[Task], int]:
        stmt = select(Task).where(Task.project_id == project_id).options(joinedload(Task.assignee))
        if flt.status:
            stmt = stmt.where(Task.status == flt.status)
        if flt.priority:
            stmt = stmt.where(Task.priority == flt.priority)
        if flt.assignee_id:
            stmt = stmt.where(Task.assignee_id == flt.assignee_id)
        if flt.due_before:
            stmt = stmt.where(Task.due_date <= flt.due_before)
        if flt.q:
            stmt = stmt.where(
                or_(
                    Task.title.icontains(flt.q, autoescape=True),
                    Task.description.icontains(flt.q, autoescape=True),
                )
            )
        return self.paginate(apply_sort(stmt, sort, self.sort_fields, Task.id), params)

    def due_soon(self, start: date, end: date, params: PageParams) -> tuple[list[Task], int]:
        return self.paginate(self.due_soon_query(start, end), params)

    @staticmethod
    def due_soon_query(start: date, end: date):
        return (
            select(Task)
            .where(Task.due_date.between(start, end), Task.status != TaskStatus.done)
            .options(joinedload(Task.assignee))
            .order_by(Task.due_date, Task.status)
        )

    def get_detail(self, task_id: int) -> Task | None:
        stmt = (
            select(Task)
            .where(Task.id == task_id)
            .options(
                joinedload(Task.assignee),
                joinedload(Task.project),
                selectinload(Task.comments).joinedload(Comment.author),
                selectinload(Task.attachments),
            )
        )
        return self.session.scalar(stmt)


class CommentRepository(BaseRepository[Comment]):
    model = Comment

    def list_for_task(self, task_id: int) -> list[Comment]:
        stmt = (
            select(Comment)
            .where(Comment.task_id == task_id)
            .options(joinedload(Comment.author))
            .order_by(Comment.created_at, Comment.id)
        )
        return list(self.session.scalars(stmt))


class AttachmentRepository(BaseRepository[Attachment]):
    model = Attachment

    def list_for_task(self, task_id: int) -> list[Attachment]:
        stmt = select(Attachment).where(Attachment.task_id == task_id).order_by(Attachment.id)
        return list(self.session.scalars(stmt))

    def keys_for_project(self, project_id: int) -> list[str]:
        stmt = (
            select(Attachment.storage_key)
            .join(Task, Task.id == Attachment.task_id)
            .where(Task.project_id == project_id)
        )
        return list(self.session.scalars(stmt))


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    model = RefreshToken

    def get(self, obj_id: str) -> RefreshToken | None:
        return self.session.get(RefreshToken, obj_id)

    def revoke_family(self, family: str, when: datetime) -> None:
        self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.family == family, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=when)
        )
        self.session.commit()


class OAuthAccountRepository(BaseRepository[OAuthAccount]):
    model = OAuthAccount

    def find(self, provider: str, provider_user_id: str) -> OAuthAccount | None:
        stmt = (
            select(OAuthAccount)
            .where(
                OAuthAccount.provider == provider,
                OAuthAccount.provider_user_id == provider_user_id,
            )
            .options(joinedload(OAuthAccount.user))
        )
        return self.session.scalar(stmt)
