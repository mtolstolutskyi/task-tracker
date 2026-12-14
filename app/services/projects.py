from app.errors import NotFoundError, UnprocessableError
from app.models import Project
from app.pagination import PageParams
from app.repositories import AttachmentRepository, ProjectRepository, UserRepository
from app.repositories.repos import ProjectFilter
from app.schemas import ProjectCreate, ProjectUpdate
from app.storage import LocalStorage


class ProjectService:
    def __init__(
        self,
        repo: ProjectRepository,
        users: UserRepository,
        attachments: AttachmentRepository,
        storage: LocalStorage,
    ):
        self.repo = repo
        self.users = users
        self.attachments = attachments
        self.storage = storage

    def list_projects(
        self, flt: ProjectFilter, params: PageParams, sort: str | None
    ) -> tuple[list[Project], int]:
        return self.repo.search(flt, params, sort)

    def get_project(self, project_id: int) -> Project:
        project = self.repo.get_detail(project_id)
        if project is None:
            raise NotFoundError(f"Project {project_id} not found")
        return project

    def create_project(self, data: ProjectCreate) -> Project:
        self._ensure_owner(data.owner_id)
        project = self.repo.add(Project(**data.model_dump()))
        return self.get_project(project.id)

    def update_project(self, project_id: int, data: ProjectUpdate) -> Project:
        project = self.get_project(project_id)
        changes = data.model_dump(exclude_unset=True)
        if changes.get("owner_id") is not None:
            self._ensure_owner(changes["owner_id"])
        elif "owner_id" in changes:
            changes.pop("owner_id")
        for field, value in changes.items():
            setattr(project, field, value)
        self.repo.save(project)
        return self.get_project(project_id)

    def delete_project(self, project_id: int) -> None:
        project = self.get_project(project_id)
        keys = self.attachments.keys_for_project(project_id)
        self.repo.delete(project)
        for key in keys:
            self.storage.delete(key)

    def _ensure_owner(self, owner_id: int) -> None:
        if self.users.get(owner_id) is None:
            raise UnprocessableError(f"Owner {owner_id} does not exist")
