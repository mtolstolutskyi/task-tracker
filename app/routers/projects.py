from datetime import date

from fastapi import APIRouter, Depends, Query, status

from app.deps import get_project_service, get_task_service
from app.docs import problems
from app.models import TaskPriority, TaskStatus
from app.pagination import Page, PageParams, page_params
from app.repositories.repos import ProjectFilter, TaskFilter
from app.schemas import (
    ProjectCreate,
    ProjectDetail,
    ProjectRead,
    ProjectUpdate,
    TaskCreate,
    TaskDetail,
    TaskRead,
)
from app.services.projects import ProjectService
from app.services.tasks import TaskService

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get(
    "",
    response_model=Page[ProjectRead],
    summary="Список проєктів",
    responses=problems(400, 422),
)
def list_projects(
    owner_id: int | None = Query(None, gt=0),
    q: str | None = Query(None, min_length=2, description="Пошук за назвою"),
    sort: str | None = Query(None, description="Напр.: name, -created_at, -tasks_count"),
    params: PageParams = Depends(page_params),
    service: ProjectService = Depends(get_project_service),
):
    items, total = service.list_projects(ProjectFilter(owner_id=owner_id, q=q), params, sort)
    return Page.build(items, total, params)


@router.post(
    "",
    response_model=ProjectDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Створити проєкт",
    responses=problems(422),
)
def create_project(data: ProjectCreate, service: ProjectService = Depends(get_project_service)):
    """Власник `owner_id` має існувати, інакше 422."""
    return service.create_project(data)


@router.get(
    "/{project_id}",
    response_model=ProjectDetail,
    summary="Отримати проєкт",
    responses=problems(404),
)
def get_project(project_id: int, service: ProjectService = Depends(get_project_service)):
    """Проєкт разом із власником і задачами (з виконавцями)."""
    return service.get_project(project_id)


@router.patch(
    "/{project_id}",
    response_model=ProjectDetail,
    summary="Змінити проєкт",
    responses=problems(404, 422),
)
def update_project(
    project_id: int,
    data: ProjectUpdate,
    service: ProjectService = Depends(get_project_service),
):
    return service.update_project(project_id, data)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити проєкт",
    responses=problems(404),
)
def delete_project(project_id: int, service: ProjectService = Depends(get_project_service)):
    """Разом із проєктом видаляються всі його задачі, коментарі та файли."""
    service.delete_project(project_id)


@router.get(
    "/{project_id}/tasks",
    response_model=Page[TaskRead],
    summary="Задачі проєкту",
    responses=problems(400, 404, 422),
)
def list_project_tasks(
    project_id: int,
    status_: TaskStatus | None = Query(None, alias="status"),
    priority: TaskPriority | None = None,
    assignee_id: int | None = Query(None, gt=0),
    due_before: date | None = None,
    q: str | None = Query(None, min_length=2, description="Пошук у назві та описі"),
    sort: str | None = Query(None, description="Напр.: -priority, due_date, title"),
    params: PageParams = Depends(page_params),
    service: TaskService = Depends(get_task_service),
):
    """Фільтри `status`, `priority`, `assignee_id`, `due_before`, пошук `q`."""
    flt = TaskFilter(
        status=status_, priority=priority, assignee_id=assignee_id, q=q, due_before=due_before
    )
    items, total = service.list_tasks(project_id, flt, params, sort)
    return Page.build(items, total, params)


@router.post(
    "/{project_id}/tasks",
    response_model=TaskDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Створити задачу",
    responses=problems(404, 422),
)
def create_task(
    project_id: int, data: TaskCreate, service: TaskService = Depends(get_task_service)
):
    """Виконавець має існувати, термін не може бути в минулому."""
    return service.create_task(project_id, data)
