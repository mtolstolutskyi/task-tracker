import csv
import time
from collections import Counter
from collections.abc import Callable
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.integrations.holidays import ExternalServiceError, HolidayClient
from app.models import Project, Task, TaskStatus

COLUMNS = ["id", "title", "status", "priority", "assignee", "due_date", "due_note"]


def build_project_report(
    project_id: int,
    session_factory: Callable[[], Session],
    holidays: HolidayClient,
    report_dir: str,
    delay: float,
) -> dict:
    with session_factory() as session:
        project = session.get(Project, project_id)
        if project is None:
            raise ValueError(f"Project {project_id} not found")
        tasks = list(
            session.scalars(
                select(Task)
                .where(Task.project_id == project_id)
                .options(joinedload(Task.assignee))
                .order_by(Task.due_date, Task.id)
            )
        )
        project_name = project.name
    today = date.today()
    calendar_ok = True
    rows = []
    for task in tasks:
        time.sleep(delay / max(len(tasks), 1))
        note = ""
        if task.due_date:
            if task.due_date.weekday() >= 5:
                note = "вихідний"
            try:
                holiday = holidays.holiday_on(task.due_date)
            except ExternalServiceError:
                calendar_ok = False
                holiday = None
            if holiday:
                note = f"свято: {holiday.local_name}"
        rows.append(
            [
                task.id,
                task.title,
                task.status,
                task.priority,
                task.assignee.full_name if task.assignee else "",
                task.due_date.isoformat() if task.due_date else "",
                note,
            ]
        )
    path = Path(report_dir)
    path.mkdir(parents=True, exist_ok=True)
    file = path / f"project_{project_id}_{int(time.time() * 1000)}.csv"
    with file.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    overdue = sum(
        1 for t in tasks if t.due_date and t.due_date < today and t.status != TaskStatus.done
    )
    return {
        "project": project_name,
        "tasks": len(tasks),
        "by_status": dict(Counter(str(t.status) for t in tasks)),
        "overdue": overdue,
        "due_on_day_off": sum(1 for r in rows if r[-1]),
        "calendar_available": calendar_ok,
        "file": str(file),
    }
