from fastapi import APIRouter, Depends, Query, status

from app.deps import current_user, get_task_service
from app.docs import problems
from app.models import User
from app.pagination import Page, PageParams, page_params
from app.schemas import CommentCreate, CommentRead, TaskDetail, TaskRead, TaskUpdate
from app.services.tasks import TaskService

router = APIRouter(tags=["tasks"])


@router.get(
    "/tasks/due-soon",
    response_model=Page[TaskRead],
    summary="Незавершені задачі з наближенням терміну",
    responses=problems(422),
)
def due_soon(
    days: int = Query(7, ge=0, le=365, description="Скільки днів від сьогодні"),
    params: PageParams = Depends(page_params),
    service: TaskService = Depends(get_task_service),
):
    """Задачі всіх проєктів, у яких термін у найближчі `days` днів, а статус не `done`."""
    items, total = service.due_soon(days, params)
    return Page.build(items, total, params)


@router.get(
    "/tasks/{task_id}",
    response_model=TaskDetail,
    summary="Отримати задачу",
    responses=problems(404),
)
def get_task(task_id: int, service: TaskService = Depends(get_task_service)):
    """Задача разом із проєктом, виконавцем, коментарями та вкладеннями."""
    return service.get_task(task_id)


@router.patch(
    "/tasks/{task_id}",
    response_model=TaskDetail,
    summary="Змінити задачу",
    responses=problems(403, 404, 422),
)
def update_task(
    task_id: int,
    data: TaskUpdate,
    actor: User = Depends(current_user),
    service: TaskService = Depends(get_task_service),
):
    """Власник проєкту або admin змінюють будь-які поля, виконавець - лише `status`."""
    return service.update_task(task_id, data, actor)


@router.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити задачу",
    responses=problems(403, 404),
)
def delete_task(
    task_id: int,
    actor: User = Depends(current_user),
    service: TaskService = Depends(get_task_service),
):
    """Власник проєкту або admin. Разом із задачею видаляються коментарі та файли."""
    service.delete_task(task_id, actor)


@router.get(
    "/tasks/{task_id}/comments",
    response_model=list[CommentRead],
    tags=["comments"],
    summary="Коментарі задачі",
    responses=problems(404),
)
def list_comments(task_id: int, service: TaskService = Depends(get_task_service)):
    return service.list_comments(task_id)


@router.post(
    "/tasks/{task_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
    tags=["comments"],
    summary="Додати коментар",
    responses=problems(404, 422),
)
def add_comment(
    task_id: int,
    data: CommentCreate,
    user: User = Depends(current_user),
    service: TaskService = Depends(get_task_service),
):
    """Автор коментаря - поточний користувач з токена."""
    return service.add_comment(task_id, data, user.id)


@router.delete(
    "/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["comments"],
    summary="Видалити коментар",
    responses=problems(403, 404),
)
def delete_comment(
    comment_id: int,
    actor: User = Depends(current_user),
    service: TaskService = Depends(get_task_service),
):
    """Автор коментаря, власник проєкту або admin."""
    service.delete_comment(comment_id, actor)
