from app.errors import ForbiddenError, NotFoundError
from app.models import Attachment, Task, User
from app.permissions import can_manage_project, can_work_on_task
from app.repositories import AttachmentRepository, TaskRepository
from app.storage import LocalStorage


class AttachmentService:
    def __init__(self, repo: AttachmentRepository, tasks: TaskRepository, storage: LocalStorage):
        self.repo = repo
        self.tasks = tasks
        self.storage = storage

    def list_attachments(self, task_id: int) -> list[Attachment]:
        self._ensure_task(task_id)
        return self.repo.list_for_task(task_id)

    def add_attachment(
        self, task_id: int, filename: str, content_type: str, data: bytes, actor: User
    ) -> Attachment:
        task = self._ensure_task(task_id)
        if not can_work_on_task(actor, task):
            raise ForbiddenError("Only the project owner, admin or assignee can attach files")
        key = self.storage.save(data)
        attachment = Attachment(
            task_id=task_id,
            filename=filename,
            content_type=content_type,
            size=len(data),
            storage_key=key,
        )
        try:
            return self.repo.add(attachment)
        except Exception:
            self.storage.delete(key)
            raise

    def get_attachment(self, attachment_id: int) -> Attachment:
        attachment = self.repo.get(attachment_id)
        if attachment is None or not self.storage.path(attachment.storage_key).exists():
            raise NotFoundError(f"Attachment {attachment_id} not found")
        return attachment

    def file_path(self, attachment: Attachment):
        return self.storage.path(attachment.storage_key)

    def delete_attachment(self, attachment_id: int, actor: User) -> None:
        attachment = self.repo.get(attachment_id)
        if attachment is None:
            raise NotFoundError(f"Attachment {attachment_id} not found")
        if not can_manage_project(actor, attachment.task.project):
            raise ForbiddenError("Only the project owner or admin can delete files")
        key = attachment.storage_key
        self.repo.delete(attachment)
        self.storage.delete(key)

    def _ensure_task(self, task_id: int) -> Task:
        task = self.tasks.get(task_id)
        if task is None:
            raise NotFoundError(f"Task {task_id} not found")
        return task
