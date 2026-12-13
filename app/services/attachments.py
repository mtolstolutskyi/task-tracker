from app.errors import NotFoundError
from app.models import Attachment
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
        self, task_id: int, filename: str, content_type: str, data: bytes
    ) -> Attachment:
        self._ensure_task(task_id)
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

    def delete_attachment(self, attachment_id: int) -> None:
        attachment = self.repo.get(attachment_id)
        if attachment is None:
            raise NotFoundError(f"Attachment {attachment_id} not found")
        key = attachment.storage_key
        self.repo.delete(attachment)
        self.storage.delete(key)

    def _ensure_task(self, task_id: int) -> None:
        if self.tasks.get(task_id) is None:
            raise NotFoundError(f"Task {task_id} not found")
