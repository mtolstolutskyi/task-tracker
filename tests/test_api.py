from datetime import date, timedelta

from sqlalchemy import event


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "database": "ok", "env": "dev"}


def test_user_crud(client):
    created = client.post(
        "/users", json={"email": "a@example.com", "full_name": "Anna", "password": "Secret123"}
    )
    assert created.status_code == 201
    user_id = created.json()["id"]
    assert client.get(f"/users/{user_id}").json()["email"] == "a@example.com"
    patched = client.patch(f"/users/{user_id}", json={"full_name": "Anna B"})
    assert patched.json()["full_name"] == "Anna B"
    assert client.delete(f"/users/{user_id}").status_code == 204
    assert client.get(f"/users/{user_id}").status_code == 404


def test_duplicate_email_is_conflict(client, owner):
    response = client.post(
        "/users", json={"email": owner["email"], "full_name": "Copy", "password": "Secret123"}
    )
    assert response.status_code == 409
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["type"] == "/problems/conflict"


def test_validation_error_format(client):
    response = client.post("/users", json={"email": "bad", "full_name": "A", "password": "123"})
    body = response.json()
    assert response.status_code == 422
    assert body["title"] == "Unprocessable Entity"
    assert {e["field"] for e in body["errors"]} == {"email", "full_name", "password"}


def test_project_with_nested_tasks(client, project, owner):
    for title in ("First task", "Second task"):
        client.post(f"/projects/{project['id']}/tasks", json={"title": title})
    detail = client.get(f"/projects/{project['id']}").json()
    assert detail["owner"]["id"] == owner["id"]
    assert detail["tasks_count"] == 2
    assert [t["title"] for t in detail["tasks"]] == ["First task", "Second task"]


def test_task_filters_sort_and_pagination(client, project):
    url = f"/projects/{project['id']}/tasks"
    for i, priority in enumerate(["low", "high", "medium", "high", "low"]):
        client.post(url, json={"title": f"Task {i}", "priority": priority})
    page = client.get(url, params={"size": 2, "page": 2}).json()
    assert page["total"] == 5 and page["pages"] == 3 and len(page["items"]) == 2
    high = client.get(url, params={"priority": "high"}).json()
    assert high["total"] == 2
    ordered = client.get(url, params={"sort": "-priority"}).json()["items"]
    assert [t["priority"] for t in ordered] == ["high", "high", "medium", "low", "low"]
    bad = client.get(url, params={"sort": "password"})
    assert bad.status_code == 400 and bad.json()["type"] == "/problems/invalid-sort"


def test_task_business_rules(client, project):
    url = f"/projects/{project['id']}/tasks"
    past = (date.today() - timedelta(days=1)).isoformat()
    assert client.post(url, json={"title": "Old", "due_date": past}).status_code == 422
    assert client.post(url, json={"title": "Ghost", "assignee_id": 999}).status_code == 422
    assert client.post("/projects/999/tasks", json={"title": "Lost"}).status_code == 404


def test_comments(client, project, admin):
    task = client.post(f"/projects/{project['id']}/tasks", json={"title": "Commented"}).json()
    comment = client.post(f"/tasks/{task['id']}/comments", json={"body": "Hi"})
    assert comment.status_code == 201
    assert comment.json()["author"]["id"] == admin
    detail = client.get(f"/tasks/{task['id']}").json()
    assert detail["project"]["id"] == project["id"] and len(detail["comments"]) == 1


def test_delete_owner_with_projects_is_conflict(client, project, owner):
    assert client.delete(f"/users/{owner['id']}").status_code == 409


def test_project_list_has_no_n_plus_one(client, engine):
    def count_queries(n_projects: int) -> int:
        for i in range(n_projects):
            user = client.post(
                "/users",
                json={
                    "email": f"o{n_projects}_{i}@example.com",
                    "full_name": "Owner",
                    "role": "project_manager",
                    "password": "Secret123",
                },
            ).json()
            project = client.post(
                "/projects", json={"name": f"Project {i}", "owner_id": user["id"]}
            ).json()
            client.post(f"/projects/{project['id']}/tasks", json={"title": "Task"})
        statements = []

        def listener(conn, cursor, statement, *rest):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", listener)
        client.get("/projects", params={"size": 100})
        event.remove(engine, "before_cursor_execute", listener)
        return len(statements)

    assert count_queries(3) == count_queries(10)
