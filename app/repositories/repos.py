from sqlalchemy import select

from app.models import Comment, Project, Task, User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email))


class ProjectRepository(BaseRepository[Project]):
    model = Project


class TaskRepository(BaseRepository[Task]):
    model = Task


class CommentRepository(BaseRepository[Comment]):
    model = Comment
