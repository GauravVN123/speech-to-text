import os
import tempfile

# Point the app at a throwaway SQLite file before the app module is imported.
os.environ.setdefault("DATABASE_URL", f"sqlite:///{os.path.join(tempfile.mkdtemp(), 'test.db')}")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as c:
        yield c


def create(client, text="namaste hello", **extra):
    body = {"text": text, "language": "hi-IN+en-IN", **extra}
    response = client.post("/api/transcriptions", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_index_serves_frontend(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Speech to Text" in response.text


def test_create_and_get(client):
    created = create(client, text="  Mera naam Gaurav hai  ", duration_seconds=3.2)
    assert created["text"] == "Mera naam Gaurav hai"  # whitespace trimmed
    assert created["source"] == "browser"
    assert created["duration_seconds"] == 3.2
    assert created["created_at"] and created["updated_at"]

    fetched = client.get(f"/api/transcriptions/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == created["id"]


def test_create_rejects_blank_text(client):
    response = client.post("/api/transcriptions", json={"text": "    "})
    assert response.status_code == 422


def test_create_rejects_negative_duration(client):
    response = client.post("/api/transcriptions", json={"text": "hi", "duration_seconds": -1})
    assert response.status_code == 422


def test_list_is_newest_first_and_paginated(client):
    for i in range(5):
        create(client, text=f"line {i}")
    page = client.get("/api/transcriptions", params={"limit": 2, "offset": 0}).json()
    assert page["total"] == 5
    assert [item["text"] for item in page["items"]] == ["line 4", "line 3"]
    page2 = client.get("/api/transcriptions", params={"limit": 2, "offset": 2}).json()
    assert [item["text"] for item in page2["items"]] == ["line 2", "line 1"]


def test_search_is_case_insensitive_and_literal(client):
    create(client, text="Hello world")
    create(client, text="100% sure")
    create(client, text="something else")

    hits = client.get("/api/transcriptions", params={"q": "HELLO"}).json()
    assert hits["total"] == 1 and hits["items"][0]["text"] == "Hello world"

    # '%' must match literally, not as a wildcard.
    literal = client.get("/api/transcriptions", params={"q": "%"}).json()
    assert literal["total"] == 1 and literal["items"][0]["text"] == "100% sure"


def test_update_partial_fields(client):
    created = create(client, text="old text", language="en-IN")
    response = client.put(f"/api/transcriptions/{created['id']}", json={"text": "new text"})
    assert response.status_code == 200
    body = response.json()
    assert body["text"] == "new text"
    assert body["language"] == "en-IN"  # untouched field preserved


def test_update_requires_some_field(client):
    created = create(client)
    response = client.put(f"/api/transcriptions/{created['id']}", json={})
    assert response.status_code == 422


def test_delete(client):
    created = create(client)
    assert client.delete(f"/api/transcriptions/{created['id']}").status_code == 204
    assert client.get(f"/api/transcriptions/{created['id']}").status_code == 404


def test_missing_record_returns_404(client):
    assert client.get("/api/transcriptions/9999").status_code == 404
    assert client.put("/api/transcriptions/9999", json={"text": "x"}).status_code == 404
    assert client.delete("/api/transcriptions/9999").status_code == 404
