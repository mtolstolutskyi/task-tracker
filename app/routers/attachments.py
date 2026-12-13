from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse

from app.config import settings
from app.deps import current_user, get_attachment_service
from app.docs import problems
from app.files import check_type, clean_filename, read_limited
from app.models import User
from app.schemas import AttachmentRead
from app.services.attachments import AttachmentService

router = APIRouter(tags=["attachments"])


@router.post(
    "/tasks/{task_id}/attachments",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Долучити файл до задачі",
    responses=problems(403, 404, 413, 415, 422),
)
async def upload_attachment(
    task_id: int,
    file: UploadFile = File(description="PNG, JPEG, PDF або текстовий файл"),
    actor: User = Depends(current_user),
    service: AttachmentService = Depends(get_attachment_service),
):
    """
    Приймає файл у `multipart/form-data`. Перевіряє розмір (не більше `MAX_UPLOAD_MB`)
    і тип: заявлений `Content-Type` має бути дозволеним і збігатися з сигнатурою вмісту.
    Долучати файли можуть власник проєкту, admin і виконавець задачі.
    """
    data = await read_limited(file, settings.max_upload_bytes)
    content_type = check_type(file.content_type, data)
    return service.add_attachment(task_id, clean_filename(file.filename), content_type, data, actor)


@router.get(
    "/tasks/{task_id}/attachments",
    response_model=list[AttachmentRead],
    summary="Список файлів задачі",
    responses=problems(404),
)
def list_attachments(task_id: int, service: AttachmentService = Depends(get_attachment_service)):
    return service.list_attachments(task_id)


@router.get(
    "/attachments/{attachment_id}",
    response_class=FileResponse,
    summary="Завантажити файл",
    responses={200: {"description": "Вміст файлу"}, **problems(404)},
)
def download_attachment(
    attachment_id: int, service: AttachmentService = Depends(get_attachment_service)
):
    """Повертає файл з оригінальною назвою в заголовку `Content-Disposition`."""
    attachment = service.get_attachment(attachment_id)
    return FileResponse(
        service.file_path(attachment),
        media_type=attachment.content_type,
        filename=attachment.filename,
    )


@router.delete(
    "/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити файл",
    responses=problems(403, 404),
)
def delete_attachment(
    attachment_id: int,
    actor: User = Depends(current_user),
    service: AttachmentService = Depends(get_attachment_service),
):
    """Власник проєкту або admin."""
    service.delete_attachment(attachment_id, actor)
