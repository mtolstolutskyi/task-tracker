from fastapi import APIRouter, Depends, status

from app.deps import current_user, get_auth_service, get_claims
from app.docs import problems
from app.models import User
from app.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenPair, UserRead
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Реєстрація",
    responses=problems(409, 422),
)
def register(data: RegisterRequest, service: AuthService = Depends(get_auth_service)):
    """Новий користувач отримує роль `member`. Пароль зберігається тільки як хеш bcrypt."""
    return service.register(data)


@router.post("/login", response_model=TokenPair, summary="Вхід", responses=problems(401, 422))
def login(data: LoginRequest, service: AuthService = Depends(get_auth_service)):
    """Повертає пару токенів: короткий access (JWT) і довший refresh."""
    return service.login(data.email, data.password)


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Оновити токени",
    responses=problems(401, 422),
)
def refresh(data: RefreshRequest, service: AuthService = Depends(get_auth_service)):
    """
    Видає нову пару, а старий refresh-токен відкликає (ротація). Повторне використання
    вже відкликаного refresh-токена закриває весь сеанс.
    """
    return service.refresh(data.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Вихід",
    responses=problems(401),
)
def logout(claims: dict = Depends(get_claims), service: AuthService = Depends(get_auth_service)):
    """Відкликає сеанс: і access-, і refresh-токени цього входу перестають діяти."""
    service.authenticate(claims)
    service.logout(claims)


@router.get("/me", response_model=UserRead, summary="Поточний користувач", responses=problems(401))
def me(user: User = Depends(current_user)):
    return user
