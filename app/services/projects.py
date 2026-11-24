from app.models import Project
from app.repositories import ProjectRepository, UserRepository


class ProjectService:
    def __init__(self, repo: ProjectRepository, users: UserRepository):
        self.repo = repo
        self.users = users

    def list_projects(self) -> list[Project]:
        return self.repo.list_all()

    def create_project(self, name: str, owner_id: int, description: str | None = None) -> Project:
        if self.users.get(owner_id) is None:
            raise LookupError("owner not found")
        return self.repo.add(Project(name=name, owner_id=owner_id, description=description))
