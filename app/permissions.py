from app.errors import ForbiddenError
from app.models import Project, Task, User, UserRole


def is_admin(user: User) -> bool:
    return user.role == UserRole.admin


def can_manage_project(user: User, project: Project) -> bool:
    return is_admin(user) or project.owner_id == user.id


def ensure_project_manager(user: User, project: Project) -> None:
    if not can_manage_project(user, project):
        raise ForbiddenError(f"Only the owner of project {project.id} or admin can do this")


def can_work_on_task(user: User, task: Task) -> bool:
    return can_manage_project(user, task.project) or task.assignee_id == user.id
