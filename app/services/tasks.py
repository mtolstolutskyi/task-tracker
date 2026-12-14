from datetime import date, timedelta

from app.errors import ForbiddenError, NotFoundError, UnprocessableError
from app.models import Comment, Project, Task, User
from app.pagination import PageParams
from app.permissions import can_manage_project, ensure_project_manager
from app.repositories import (
    CommentRepository,
    ProjectRepository,
    TaskRepository,
    UserRepository,
)
from app.repositories.repos import TaskFilter
from app.schemas import CommentCreate, TaskCreate, TaskUpdate
from app.storage import LocalStorage

ASSIGNEE_FIELDS = {"status"}


class TaskService:
    def __init__(
        self,
        repo: TaskRepository,
        projects: ProjectRepository,
        users: UserRepository,
        comments: CommentRepository,
        storage: LocalStorage,
    ):
        self.repo = repo
        self.projects = projects
        self.users = users
        self.comments = comments
        self.storage = storage

    def list_tasks(
        self, project_id: int, flt: TaskFilter, params: PageParams, sort: str | None
    ) -> tuple[list[Task], int]:
        self._ensure_project(project_id)
        return self.repo.search(project_id, flt, params, sort)

    def due_soon(self, days: int, params: PageParams) -> tuple[list[Task], int]:
        today = date.today()
        return self.repo.due_soon(today, today + timedelta(days=days), params)

    def get_task(self, task_id: int) -> Task:
        task = self.repo.get_detail(task_id)
        if task is None:
            raise NotFoundError(f"Task {task_id} not found")
        return task

    def create_task(self, project_id: int, data: TaskCreate, actor: User) -> Task:
        ensure_project_manager(actor, self._ensure_project(project_id))
        if data.assignee_id is not None:
            self._ensure_user(data.assignee_id, "Assignee")
        if data.due_date is not None and data.due_date < date.today():
            raise UnprocessableError("Due date cannot be in the past")
        task = self.repo.add(Task(project_id=project_id, **data.model_dump()))
        return self.get_task(task.id)

    def update_task(self, task_id: int, data: TaskUpdate, actor: User) -> Task:
        task = self.get_task(task_id)
        changes = data.model_dump(exclude_unset=True)
        if not can_manage_project(actor, task.project):
            if task.assignee_id != actor.id:
                raise ForbiddenError("Only the project owner, admin or assignee can edit the task")
            extra = set(changes) - ASSIGNEE_FIELDS
            if extra:
                raise ForbiddenError(f"Assignee can change only status, not: {', '.join(extra)}")
        for field in ("title", "status", "priority"):
            if field in changes and changes[field] is None:
                changes.pop(field)
        if changes.get("assignee_id") is not None:
            self._ensure_user(changes["assignee_id"], "Assignee")
        for field, value in changes.items():
            setattr(task, field, value)
        self.repo.save(task)
        return self.get_task(task_id)

    def delete_task(self, task_id: int, actor: User) -> None:
        task = self.get_task(task_id)
        ensure_project_manager(actor, task.project)
        keys = [a.storage_key for a in task.attachments]
        self.repo.delete(task)
        for key in keys:
            self.storage.delete(key)

    def list_comments(self, task_id: int) -> list[Comment]:
        self.get_task(task_id)
        return self.comments.list_for_task(task_id)

    def add_comment(self, task_id: int, data: CommentCreate, author_id: int) -> Comment:
        self.get_task(task_id)
        comment = self.comments.add(
            Comment(task_id=task_id, author_id=author_id, **data.model_dump())
        )
        self.comments.session.refresh(comment, ["author"])
        return comment

    def delete_comment(self, comment_id: int, actor: User) -> None:
        comment = self.comments.get(comment_id)
        if comment is None:
            raise NotFoundError(f"Comment {comment_id} not found")
        if comment.author_id != actor.id and not can_manage_project(actor, comment.task.project):
            raise ForbiddenError("Only the author, project owner or admin can delete a comment")
        self.comments.delete(comment)

    def _ensure_project(self, project_id: int) -> Project:
        project = self.projects.get(project_id)
        if project is None:
            raise NotFoundError(f"Project {project_id} not found")
        return project

    def _ensure_user(self, user_id: int, role: str) -> None:
        if self.users.get(user_id) is None:
            raise UnprocessableError(f"{role} {user_id} does not exist")
