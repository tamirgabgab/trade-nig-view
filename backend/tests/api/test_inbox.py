"""UT4 (ADR 0185): ``/api/inbox``."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_the_page_writes_reads_marks_and_clears_its_messages(client: TestClient) -> None:
    assert client.get("/api/inbox").json() == {"messages": [], "unread": 0, "more": False}
    posted = client.post(
        "/api/inbox", json={"title": "Could not save the layout", "link": {"view": "chart"}}
    )
    assert posted.status_code == 204
    client.post("/api/inbox", json={"title": "Deleted 3 drawings"})
    listed = client.get("/api/inbox").json()
    assert listed["unread"] == 2
    newest, oldest = listed["messages"]
    assert newest["title"] == "Deleted 3 drawings"
    assert newest["kind"] == "app"
    assert oldest["link"] == {"view": "chart", "symbol": None, "tab": None, "settings": None}

    assert client.post("/api/inbox/read", json={"ids": [oldest["id"]]}).status_code == 204
    assert client.get("/api/inbox").json()["unread"] == 1
    client.post("/api/inbox/read", json={"ids": None})
    assert client.get("/api/inbox").json()["unread"] == 0

    assert len(client.get("/api/inbox", params={"kind": "app"}).json()["messages"]) == 2
    assert client.get("/api/inbox", params={"kind": "backup"}).json()["messages"] == []
    assert client.get("/api/inbox", params={"kind": "x"}).status_code == 422
    assert client.delete("/api/inbox").status_code == 204
    assert client.get("/api/inbox").json() == {"messages": [], "unread": 0, "more": False}


def test_the_page_cannot_write_a_backend_kind_or_an_empty_title(client: TestClient) -> None:
    assert client.post("/api/inbox", json={"title": ""}).status_code == 422
    assert client.post("/api/inbox", json={"title": "x", "kind": "alert"}).status_code == 422
