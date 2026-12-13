import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import PASSWORD, bearer, login

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


@pytest.fixture
def people(client):
    result = {"admin": dict(client.headers)}
    for name, role in [
        ("pm", "project_manager"),
        ("pm2", "project_manager"),
        ("dev", "member"),
        ("outsider", "member"),
    ]:
        email = f"{name}@example.com"
        user = client.post(
            "/users",
            json={"email": email, "full_name": name.title(), "password": PASSWORD, "role": role},
        ).json()
        result[name] = bearer(login(client, email))
        result[f"{name}_id"] = user["id"]
    return result


@pytest.fixture
def board(client, people):
    project = client.post("/projects", json={"name": "Board"}, headers=people["pm"]).json()
    task = client.post(
        f"/projects/{project['id']}/tasks",
        json={"title": "Assigned task", "assignee_id": people["dev_id"]},
        headers=people["pm"],
    ).json()
    return project, task


def test_401_and_403_are_different(api, client, people):
    assert api.post("/users", json={}, headers={"Authorization": ""}).status_code == 401
    forbidden = client.post(
        "/users",
        json={"email": "x@example.com", "full_name": "X", "password": PASSWORD},
        headers=people["dev"],
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["type"] == "/problems/forbidden"
    assert client.delete(f"/users/{people['dev_id']}", headers=people["pm"]).status_code == 403


def test_project_roles_and_owner(client, people):
    assert client.post("/projects", json={"name": "Mine"}, headers=people["dev"]).status_code == 403
    own = client.post("/projects", json={"name": "Mine"}, headers=people["pm"]).json()
    assert own["owner"]["id"] == people["pm_id"]
    foreign = client.post(
        "/projects", json={"name": "Foreign", "owner_id": people["pm2_id"]}, headers=people["pm"]
    )
    assert foreign.status_code == 403
    by_admin = client.post("/projects", json={"name": "Given", "owner_id": people["pm2_id"]})
    assert by_admin.json()["owner"]["id"] == people["pm2_id"]
    to_member = client.post("/projects", json={"name": "Wrong", "owner_id": people["dev_id"]})
    assert to_member.status_code == 422


def test_only_owner_or_admin_manage_project(client, people, board):
    project, _ = board
    url = f"/projects/{project['id']}"
    assert client.patch(url, json={"name": "Hacked"}, headers=people["pm2"]).status_code == 403
    assert client.delete(url, headers=people["dev"]).status_code == 403
    change_owner = client.patch(url, json={"owner_id": people["pm2_id"]}, headers=people["pm"])
    assert change_owner.status_code == 403
    assert client.patch(url, json={"name": "Renamed"}, headers=people["pm"]).status_code == 200
    assert client.patch(url, json={"owner_id": people["pm2_id"]}).status_code == 200
    assert client.delete(url, headers=people["pm"]).status_code == 403
    assert client.delete(url, headers=people["pm2"]).status_code == 204


def test_task_permissions(client, people, board):
    project, task = board
    url = f"/tasks/{task['id']}"
    new_task = client.post(
        f"/projects/{project['id']}/tasks", json={"title": "Nope"}, headers=people["dev"]
    )
    assert new_task.status_code == 403
    assert (
        client.patch(url, json={"status": "in_progress"}, headers=people["dev"]).status_code == 200
    )
    title = client.patch(url, json={"title": "Renamed"}, headers=people["dev"])
    assert title.status_code == 403
    assert "title" in title.json()["detail"]
    assert client.patch(url, json={"status": "done"}, headers=people["outsider"]).status_code == 403
    assert client.delete(url, headers=people["dev"]).status_code == 403
    assert client.get(url, headers=people["outsider"]).status_code == 200


def test_comment_delete_permissions(client, people, board):
    _, task = board
    comment = client.post(
        f"/tasks/{task['id']}/comments", json={"body": "Hello"}, headers=people["dev"]
    ).json()
    url = f"/comments/{comment['id']}"
    assert client.delete(url, headers=people["outsider"]).status_code == 403
    assert client.delete(url, headers=people["dev"]).status_code == 204


def test_attachment_permissions(client, people, board):
    _, task = board
    url = f"/tasks/{task['id']}/attachments"
    files = {"file": ("a.png", PNG, "image/png")}
    assert client.post(url, files=files, headers=people["outsider"]).status_code == 403
    uploaded = client.post(url, files=files, headers=people["dev"])
    assert uploaded.status_code == 201
    delete_url = f"/attachments/{uploaded.json()['id']}"
    assert client.delete(delete_url, headers=people["dev"]).status_code == 403
    assert client.delete(delete_url, headers=people["pm"]).status_code == 204


def test_report_permissions(client, people, board):
    project, _ = board
    url = f"/projects/{project['id']}/reports"
    assert client.post(url, headers=people["dev"]).status_code == 403
    assert client.post(url, headers=people["pm"]).status_code == 202


def test_user_can_edit_only_own_profile(client, people):
    own = f"/users/{people['dev_id']}"
    assert (
        client.patch(own, json={"full_name": "Dev Renamed"}, headers=people["dev"]).status_code
        == 200
    )
    assert client.patch(own, json={"role": "admin"}, headers=people["dev"]).status_code == 403
    other = f"/users/{people['outsider_id']}"
    assert client.patch(other, json={"full_name": "Xx"}, headers=people["dev"]).status_code == 403
    assert client.patch(other, json={"role": "project_manager"}).status_code == 200


def test_cors(api, admin):
    allowed = "http://localhost:5173"
    preflight = api.options(
        "/projects",
        headers={
            "Origin": allowed,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == allowed
    assert "Authorization" in preflight.headers["access-control-allow-headers"]
    unauthorized = api.get("/projects", headers={"Origin": allowed})
    assert unauthorized.status_code == 401
    assert unauthorized.headers["access-control-allow-origin"] == allowed
    evil = api.options(
        "/projects",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "DELETE"},
    )
    assert evil.status_code == 400
    assert "access-control-allow-origin" not in evil.headers


def test_security_headers(api):
    response = api.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert (
        response.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    )
    assert "strict-transport-security" not in response.headers
    with TestClient(app, base_url="https://testserver") as secure:
        assert secure.get("/health").headers["strict-transport-security"].startswith("max-age=")


def test_search_escapes_like_wildcards(client, people):
    for name in ("Plan %d", "Plan done"):
        client.post("/projects", json={"name": name}, headers=people["pm"])
    found = client.get("/projects", params={"q": "%d"}).json()["items"]
    assert [p["name"] for p in found] == ["Plan %d"]
