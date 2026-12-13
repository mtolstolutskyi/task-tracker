from pathlib import Path

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import get_session_factory
from app.deps import current_user, get_project_service
from app.docs import problems
from app.errors import ConflictError, NotFoundError
from app.integrations.holidays import HolidayClient, get_holiday_client
from app.jobs import Job, JobQueue, JobStatus, get_job_queue
from app.models import User
from app.permissions import ensure_project_manager
from app.reports import build_project_report
from app.schemas import JobRead
from app.services.projects import ProjectService

router = APIRouter(tags=["reports"])


def job_view(job: Job) -> dict:
    result = {k: v for k, v in (job.result or {}).items() if k != "file"} or None
    return {**job.__dict__, "result": result}


@router.post(
    "/projects/{project_id}/reports",
    response_model=JobRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Запустити формування звіту по проєкту",
    responses=problems(403, 404),
)
def start_report(
    project_id: int,
    response: Response,
    actor: User = Depends(current_user),
    projects: ProjectService = Depends(get_project_service),
    jobs: JobQueue = Depends(get_job_queue),
    session_factory: sessionmaker = Depends(get_session_factory),
    holidays: HolidayClient = Depends(get_holiday_client),
):
    """
    Звіт (CSV із задачами і позначкою, чи термін припадає на вихідний або свято) формується
    у фоновому потоці. Запускати може власник проєкту або admin. Відповідь 202 приходить
    одразу, стан видно на `GET /jobs/{id}`.
    """
    ensure_project_manager(actor, projects.get_project(project_id))
    job = jobs.submit(
        "project_report",
        build_project_report,
        project_id,
        session_factory,
        holidays,
        settings.report_dir,
        settings.report_delay_seconds,
    )
    response.headers["Location"] = f"/jobs/{job.id}"
    return job_view(job)


@router.get(
    "/jobs/{job_id}", response_model=JobRead, summary="Стан фонової задачі", responses=problems(404)
)
def get_job(job_id: str, jobs: JobQueue = Depends(get_job_queue)):
    return job_view(find_job(jobs, job_id))


@router.get(
    "/jobs/{job_id}/file",
    response_class=FileResponse,
    summary="Завантажити готовий звіт",
    responses={200: {"description": "CSV-файл"}, **problems(404, 409)},
)
def download_report(job_id: str, jobs: JobQueue = Depends(get_job_queue)):
    job = find_job(jobs, job_id)
    if job.status != JobStatus.done:
        raise ConflictError(f"Job {job_id} is {job.status}")
    path = Path(job.result["file"])
    return FileResponse(path, media_type="text/csv", filename=path.name)


def find_job(jobs: JobQueue, job_id: str) -> Job:
    job = jobs.get(job_id)
    if job is None:
        raise NotFoundError(f"Job {job_id} not found")
    return job
