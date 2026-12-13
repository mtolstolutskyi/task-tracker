from app.errors import ConflictError, ForbiddenError, NotFoundError
from app.models import User
from app.pagination import PageParams
from app.permissions import is_admin
from app.repositories import UserRepository
from app.repositories.repos import UserFilter
from app.schemas import UserCreate, UserUpdate
from app.security import hash_password


class UserService:
    def __init__(self, repo: UserRepository):
        self.repo = repo

    def list_users(
        self, flt: UserFilter, params: PageParams, sort: str | None
    ) -> tuple[list[User], int]:
        return self.repo.search(flt, params, sort)

    def get_user(self, user_id: int) -> User:
        user = self.repo.get(user_id)
        if user is None:
            raise NotFoundError(f"User {user_id} not found")
        return user

    def create_user(self, data: UserCreate) -> User:
        self.ensure_email_free(data.email)
        fields = data.model_dump(exclude={"password"})
        return self.repo.add(User(**fields, password_hash=hash_password(data.password)))

    def update_user(self, user_id: int, data: UserUpdate, actor: User) -> User:
        user = self.get_user(user_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        if not is_admin(actor):
            if actor.id != user_id:
                raise ForbiddenError("You can edit only your own profile")
            if "role" in changes:
                raise ForbiddenError("Only admin can change roles")
        if "email" in changes and changes["email"] != user.email:
            self.ensure_email_free(changes["email"])
        for field, value in changes.items():
            setattr(user, field, value)
        return self.repo.save(user)

    def delete_user(self, user_id: int) -> None:
        user = self.get_user(user_id)
        if self.repo.has_dependencies(user_id):
            raise ConflictError(
                f"User {user_id} owns projects or wrote comments and cannot be deleted"
            )
        self.repo.delete(user)

    def ensure_email_free(self, email: str) -> None:
        if self.repo.get_by_email(email):
            raise ConflictError(f"Email {email} is already registered")
