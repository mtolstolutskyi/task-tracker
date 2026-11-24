from fastapi import APIRouter, Depends, status

from app.deps import get_task_service
from app.schemas import CommentCreate, CommentRead, TaskDetail, TaskUpdate
from app.services.tasks import TaskService

router = APIRouter(tags=["tasks"])


@router.get("/tasks/{task_id}", response_model=TaskDetail)
def get_task(task_id: int, service: TaskService = Depends(get_task_service)):
    return service.get_task(task_id)


@router.patch("/tasks/{task_id}", response_model=TaskDetail)
def update_task(task_id: int, data: TaskUpdate, service: TaskService = Depends(get_task_service)):
    return service.update_task(task_id, data)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, service: TaskService = Depends(get_task_service)):
    service.delete_task(task_id)


@router.get("/tasks/{task_id}/comments", response_model=list[CommentRead], tags=["comments"])
def list_comments(task_id: int, service: TaskService = Depends(get_task_service)):
    return service.list_comments(task_id)


@router.post(
    "/tasks/{task_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
    tags=["comments"],
)
def add_comment(
    task_id: int, data: CommentCreate, service: TaskService = Depends(get_task_service)
):
    return service.add_comment(task_id, data)


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["comments"])
def delete_comment(comment_id: int, service: TaskService = Depends(get_task_service)):
    service.delete_comment(comment_id)
