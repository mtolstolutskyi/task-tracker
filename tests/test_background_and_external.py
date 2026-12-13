import time
from datetime import date, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import text

from app.config import Settings, settings
from app.repositories import TaskRepository


def wait_job(client, job_id, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = client.get(f"/jobs/{job_id}").json()
        if job["status"] in ("done", "failed"):
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_holidays_are_cached(client, calendar):
    first = client.get("/calendar/holidays", params={"year": 2026}).json()
    second = client.get("/calendar/holidays", params={"year": 2026}).json()
    assert first["source"] == "api" and second["source"] == "cache"
    assert first["holidays"][1]["local_name"] == "Різдво"
    assert calendar.calls == 1


def test_timeout_is_retried_then_503(client, calendar):
    calendar.mode = "timeout"
    response = client.get("/calendar/holidays", params={"year": 2030})
    assert response.status_code == 503
    assert response.json()["type"] == "/problems/external-service-unavailable"
    assert "timeout" in response.json()["detail"]
    assert calendar.calls == 3


def test_stale_cache_is_used_when_service_fails(client, calendar, holidays, monkeypatch):
    client.get("/calendar/holidays", params={"year": 2027})
    monkeypatch.setattr(holidays.cache, "ttl", -1)
    client.get("/calendar/holidays", params={"year": 2028})
    calendar.mode = "error"
    response = client.get("/calendar/holidays", params={"year": 2028})
    assert response.status_code == 200
    assert response.json()["source"] == "stale-cache"


def test_check_day(client):
    body = client.get("/calendar/check", params={"day": "2026-12-25"}).json()
    assert body == {
        "date": "2026-12-25",
        "is_weekend": False,
        "holiday": "Різдво",
        "working_day": False,
    }


def test_report_runs_in_background(client, project, owner, monkeypatch):
    url = f"/projects/{project['id']}/tasks"
    next_christmas = date(date.today().year, 12, 25)
    if next_christmas < date.today():
        next_christmas = next_christmas.replace(year=next_christmas.year + 1)
    client.post(url, json={"title": "On holiday", "due_date": next_christmas.isoformat()})
    client.post(url, json={"title": "No date", "assignee_id": owner["id"]})
    monkeypatch.setattr(settings, "report_delay_seconds", 0.5)

    started = time.perf_counter()
    response = client.post(f"/projects/{project['id']}/reports")
    elapsed = time.perf_counter() - started
    assert response.status_code == 202
    assert elapsed < 0.3
    job = response.json()
    assert job["status"] in ("queued", "running")
    assert response.headers["location"] == f"/jobs/{job['id']}"
    assert client.get(f"/jobs/{job['id']}/file").status_code == 409

    done = wait_job(client, job["id"])
    assert done["status"] == "done"
    assert done["result"]["tasks"] == 2 and done["result"]["due_on_day_off"] == 1
    assert "file" not in done["result"]
    csv_text = client.get(f"/jobs/{job['id']}/file").content.decode("utf-8-sig")
    assert "свято: Різдво" in csv_text and "Project Manager" in csv_text


def test_report_for_missing_project_and_job(client):
    assert client.post("/projects/999/reports").status_code == 404
    assert client.get("/jobs/nope").status_code == 404


def test_due_soon(client, project):
    url = f"/projects/{project['id']}/tasks"
    today = date.today()
    for title, days, status in [("Later", 30, "todo"), ("Soon", 3, "todo"), ("Done", 1, "done")]:
        task = client.post(
            url, json={"title": title, "due_date": (today + timedelta(days=days)).isoformat()}
        ).json()
        client.patch(f"/tasks/{task['id']}", json={"status": status})
    client.post(url, json={"title": "Tomorrow", "due_date": (today + timedelta(1)).isoformat()})
    titles = [t["title"] for t in client.get("/tasks/due-soon", params={"days": 7}).json()["items"]]
    assert titles == ["Tomorrow", "Soon"]


def test_due_soon_query_uses_index(db):
    stmt = TaskRepository.due_soon_query(date(2026, 1, 1), date(2026, 1, 8))
    sql = str(stmt.compile(compile_kwargs={"literal_binds": True}))
    plan = " ".join(row[-1] for row in db.execute(text(f"EXPLAIN QUERY PLAN {sql}")))
    assert "ix_tasks_due_date_status" in plan
    assert "TEMP B-TREE" not in plan


def test_prod_settings_are_checked():
    with pytest.raises(ValidationError):
        Settings(app_env="prod", sql_echo=True)
