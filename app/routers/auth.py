from fastapi import APIRouter, Cookie, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from app.config import settings
from app.deps import current_user, get_auth_service, get_claims, get_oauth_service
from app.docs import problems
from app.models import User
from app.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenPair, UserRead
from app.services.auth import AuthService
from app.services.oauth import STATE_COOKIE, OAuthService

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


COOKIE_PATH = "/auth/github"


@router.get(
    "/github/login",
    status_code=status.HTTP_302_FOUND,
    summary="Вхід через GitHub: перенаправлення",
    responses={302: {"description": "Перенаправлення на GitHub"}, **problems(503)},
)
def github_login(request: Request, service: OAuthService = Depends(get_oauth_service)):
    """
    Початок authorization code flow. Генерує `state` і PKCE `code_verifier`, зберігає їх
    у підписаному cookie (HttpOnly, SameSite=Lax) і перенаправляє на сторінку GitHub.
    """
    url, cookie = service.start()
    response = RedirectResponse(url, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        STATE_COOKIE,
        cookie,
        max_age=settings.oauth_state_minutes * 60,
        path=COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https" or settings.force_https,
    )
    return response


@router.get(
    "/github/callback",
    response_model=TokenPair,
    summary="Вхід через GitHub: повернення з кодом",
    responses=problems(400, 503),
)
def github_callback(
    response: Response,
    code: str | None = Query(None, max_length=200),
    state: str | None = Query(None, max_length=200),
    error: str | None = Query(None, max_length=200),
    oauth_state: str | None = Cookie(None, max_length=2000),
    service: OAuthService = Depends(get_oauth_service),
):
    """
    Перевіряє `state` з cookie, обмінює `code` на токен GitHub (з `client_secret` і
    `code_verifier`), читає профіль і підтверджений email, знаходить або створює користувача
    і видає власну пару токенів трекера.
    """
    pair = service.finish(code, state, error, oauth_state)
    response.delete_cookie(STATE_COOKIE, path=COOKIE_PATH)
    return pair
