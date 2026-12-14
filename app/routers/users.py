from fastapi import APIRouter, Depends, Query, status

from app.deps import current_user, get_user_service, require_roles
from app.docs import problems
from app.models import User, UserRole
from app.pagination import Page, PageParams, page_params
from app.repositories.repos import UserFilter
from app.schemas import UserCreate, UserRead, UserUpdate
from app.services.users import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "",
    response_model=Page[UserRead],
    summary="Список користувачів",
    responses=problems(400, 422),
)
def list_users(
    role: UserRole | None = Query(None, description="Фільтр за роллю"),
    q: str | None = Query(
        None, min_length=2, max_length=100, description="Пошук за іменем або email"
    ),
    sort: str | None = Query(None, max_length=100, description="Напр.: full_name, -created_at"),
    params: PageParams = Depends(page_params),
    service: UserService = Depends(get_user_service),
):
    items, total = service.list_users(UserFilter(role=role, q=q), params, sort)
    return Page.build(items, total, params)


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Створити користувача",
    responses=problems(403, 409, 422),
    dependencies=[Depends(require_roles(UserRole.admin))],
)
def create_user(data: UserCreate, service: UserService = Depends(get_user_service)):
    """Тільки admin. Email має бути унікальним, інакше 409."""
    return service.create_user(data)


@router.get(
    "/{user_id}", response_model=UserRead, summary="Отримати користувача", responses=problems(404)
)
def get_user(user_id: int, service: UserService = Depends(get_user_service)):
    return service.get_user(user_id)


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    summary="Змінити користувача",
    responses=problems(403, 404, 409, 422),
)
def update_user(
    user_id: int,
    data: UserUpdate,
    actor: User = Depends(current_user),
    service: UserService = Depends(get_user_service),
):
    """Admin змінює будь-кого. Інші - лише власне ім'я та email, роль змінити не можуть."""
    return service.update_user(user_id, data, actor)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити користувача",
    responses=problems(403, 404, 409),
    dependencies=[Depends(require_roles(UserRole.admin))],
)
def delete_user(user_id: int, service: UserService = Depends(get_user_service)):
    """Тільки admin. Користувача з проєктами або коментарями видалити не можна (409)."""
    service.delete_user(user_id)
