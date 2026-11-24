from app.models import User, UserRole
from app.repositories import UserRepository


class UserService:
    def __init__(self, repo: UserRepository):
        self.repo = repo

    def list_users(self) -> list[User]:
        return self.repo.list_all()

    def get_user(self, user_id: int) -> User | None:
        return self.repo.get(user_id)

    def create_user(self, email: str, full_name: str, role: UserRole = UserRole.member) -> User:
        if self.repo.get_by_email(email):
            raise ValueError("email already registered")
        return self.repo.add(User(email=email, full_name=full_name, role=role))
