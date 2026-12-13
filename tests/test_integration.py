from sqlalchemy import func, select, text

from app.models import Comment, Project, Task, User


def test_tables_are_created_by_migrations(db):
    tables = set(db.scalars(text("SELECT name FROM sqlite_master WHERE type = 'table'")))
    assert {"users", "projects", "tasks", "comments", "attachments", "alembic_version"} <= tables


def test_create_user_is_stored(client, db):
    response = client.post(
        "/users",
        json={
            "email": "new@example.com",
            "full_name": "New User",
            "role": "member",
            "password": "Secret123",
        },
    )
    assert response.status_code == 201
    stored = db.get(User, response.json()["id"])
    assert stored.email == "new@example.com" and stored.role == "member"
    assert stored.password_hash.startswith("$2b$") and "Secret123" not in stored.password_hash


def test_failed_validation_does_not_write(client, db):
    client.post("/users", json={"email": "bad", "full_name": "X"})
    assert db.scalar(select(func.count(User.id))) == 1


def test_update_task_changes_row(client, db, task):
    client.patch(f"/tasks/{task['id']}", json={"status": "done", "priority": "high"})
    db.expire_all()
    row = db.get(Task, task["id"])
    assert (row.status, row.priority) == ("done", "high")


def test_delete_project_cascades(client, db, project, owner, task):
    client.post(f"/tasks/{task['id']}/comments", json={"body": "Hi"})
    assert client.delete(f"/projects/{project['id']}").status_code == 204
    assert db.get(Project, project["id"]) is None
    assert db.scalar(select(func.count(Task.id))) == 0
    assert db.scalar(select(func.count(Comment.id))) == 0


def test_openapi_has_descriptions(client):
    spec = client.get("/openapi.json").json()
    upload = spec["paths"]["/tasks/{task_id}/attachments"]["post"]
    assert upload["summary"] == "Долучити файл до задачі"
    assert {"404", "413", "415"} <= set(upload["responses"])
    assert {t["name"] for t in spec["tags"]} >= {"projects", "attachments"}
    assert client.get("/docs").status_code == 200
