from sqlalchemy import func, select

from app.models import Attachment

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF = b"%PDF-1.7\n" + b"0" * 64


def upload(client, task_id, name, data, content_type):
    return client.post(f"/tasks/{task_id}/attachments", files={"file": (name, data, content_type)})


def test_upload_list_and_download(client, db, storage, task):
    response = upload(client, task["id"], "screen.png", PNG, "image/png")
    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "screen.png" and body["size"] == len(PNG)

    row = db.get(Attachment, body["id"])
    assert storage.path(row.storage_key).read_bytes() == PNG

    listed = client.get(f"/tasks/{task['id']}/attachments").json()
    assert [a["id"] for a in listed] == [body["id"]]
    assert client.get(f"/tasks/{task['id']}").json()["attachments"][0]["id"] == body["id"]

    download = client.get(f"/attachments/{body['id']}")
    assert download.status_code == 200
    assert download.content == PNG
    assert download.headers["content-type"] == "image/png"
    assert 'filename="screen.png"' in download.headers["content-disposition"]


def test_text_file_with_path_in_name(client, task):
    response = upload(client, task["id"], "..\\..\\notes.txt", "Нотатки".encode(), "text/plain")
    assert response.status_code == 201
    assert response.json()["filename"] == "notes.txt"


def test_too_large_file_is_rejected(client, db, task, monkeypatch):
    monkeypatch.setattr("app.config.settings.max_upload_mb", 1)
    big = b"%PDF-" + b"0" * (1024 * 1024)
    response = upload(client, task["id"], "big.pdf", big, "application/pdf")
    assert response.status_code == 413
    assert response.json()["type"] == "/problems/file-too-large"
    assert db.scalar(select(func.count(Attachment.id))) == 0


def test_wrong_type_is_rejected(client, task):
    exe = upload(client, task["id"], "run.exe", b"MZ\x90\x00", "application/x-msdownload")
    assert exe.status_code == 415
    fake = upload(client, task["id"], "photo.png", PDF, "image/png")
    assert fake.status_code == 415
    assert "does not match" in fake.json()["detail"]
    empty = upload(client, task["id"], "empty.txt", b"", "text/plain")
    assert empty.status_code == 422


def test_upload_to_missing_task(client):
    assert upload(client, 999, "a.pdf", PDF, "application/pdf").status_code == 404


def test_delete_attachment_removes_file(client, storage, task):
    body = upload(client, task["id"], "doc.pdf", PDF, "application/pdf").json()
    files = list(storage.root.iterdir())
    assert len(files) == 1
    assert client.delete(f"/attachments/{body['id']}").status_code == 204
    assert not files[0].exists()
    assert client.get(f"/attachments/{body['id']}").status_code == 404


def test_delete_task_removes_files(client, storage, task):
    upload(client, task["id"], "doc.pdf", PDF, "application/pdf")
    assert client.delete(f"/tasks/{task['id']}").status_code == 204
    assert list(storage.root.iterdir()) == []
