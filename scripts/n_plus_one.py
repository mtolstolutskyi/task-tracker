from sqlalchemy import event, select
from sqlalchemy.orm import joinedload, selectinload

from app.database import SessionLocal, engine
from app.models import Project, Task

queries: list[str] = []


@event.listens_for(engine, "before_cursor_execute")
def _count(conn, cursor, statement, parameters, context, executemany):
    queries.append(statement)


def show_projects(stmt, title: str) -> None:
    queries.clear()
    with SessionLocal() as session:
        rows = []
        for project in session.scalars(stmt).unique():
            assignees = {t.assignee.full_name for t in project.tasks if t.assignee}
            rows.append((project.name, project.owner.full_name, len(project.tasks), len(assignees)))
    print(f"\n=== {title} ===")
    for name, owner, tasks, people in rows:
        print(f"{name:<24} owner: {owner:<18} tasks: {tasks:<3} assignees: {people}")
    print(f"SQL queries executed: {len(queries)}")


lazy = select(Project).order_by(Project.id)
eager = (
    select(Project)
    .order_by(Project.id)
    .options(
        joinedload(Project.owner),
        selectinload(Project.tasks).joinedload(Task.assignee),
    )
)

show_projects(lazy, "Lazy loading (N+1)")
show_projects(eager, "Eager loading: joinedload + selectinload")
