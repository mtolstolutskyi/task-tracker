import random
import statistics
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import create_engine, text

from app.models import Base, TaskPriority, TaskStatus
from app.repositories import TaskRepository

ROWS = 200_000
RUNS = 30
USERS = 50


def build_db(path: Path):
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    Base.metadata.create_all(engine)
    today = date.today()
    rnd = random.Random(1)
    with engine.begin() as conn:
        conn.execute(text("DROP INDEX ix_tasks_due_date_status"))
        conn.execute(
            text("INSERT INTO users (email, full_name, role) VALUES (:email, :name, 'member')"),
            [{"email": f"user{n}@example.com", "name": f"User {n}"} for n in range(1, USERS + 1)],
        )
        conn.execute(text("INSERT INTO projects (name, owner_id) VALUES ('Big project', 1)"))
        conn.execute(
            text(
                "INSERT INTO tasks (project_id, title, status, priority, assignee_id, due_date) "
                "VALUES (1, :title, :status, :priority, :assignee, :due)"
            ),
            [
                {
                    "title": f"Task {i}",
                    "status": rnd.choice(list(TaskStatus)).value,
                    "priority": rnd.choice(list(TaskPriority)).value,
                    "assignee": rnd.randint(1, USERS),
                    "due": (today + timedelta(days=rnd.randint(-365, 365))).isoformat(),
                }
                for i in range(ROWS)
            ],
        )
    return engine


def measure(engine, sql: str) -> tuple[list[str], float]:
    with engine.connect() as conn:
        plan = [row[-1] for row in conn.execute(text(f"EXPLAIN QUERY PLAN {sql}"))]
        times = []
        for _ in range(RUNS):
            started = time.perf_counter()
            conn.execute(text(sql)).fetchall()
            times.append((time.perf_counter() - started) * 1000)
    return plan, statistics.median(times)


def show(title: str, plan: list[str], ms: float) -> None:
    print(f"\n{title}")
    for line in plan:
        print(f"  {line}")
    print(f"  медіана {RUNS} запусків: {ms:.2f} мс")


def main():
    today = date.today()
    stmt = TaskRepository.due_soon_query(today, today + timedelta(days=7))
    sql = str(stmt.compile(compile_kwargs={"literal_binds": True}))
    with tempfile.TemporaryDirectory() as tmp:
        engine = build_db(Path(tmp) / "bench.db")
        print(f"Задач у таблиці: {ROWS}")
        print("Запит GET /tasks/due-soon?days=7:")
        print("  " + " ".join(sql.split()))
        plan, before = measure(engine, sql)
        show("БЕЗ індексу:", plan, before)
        with engine.begin() as conn:
            conn.execute(text("CREATE INDEX ix_tasks_due_date_status ON tasks (due_date, status)"))
            conn.execute(text("ANALYZE"))
        plan, after = measure(engine, sql)
        show("З індексом ix_tasks_due_date_status (due_date, status):", plan, after)
        print(f"\nПрискорення: у {before / after:.1f} раза")
        engine.dispose()


if __name__ == "__main__":
    main()
