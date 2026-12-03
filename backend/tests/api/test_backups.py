"""``/api/backups`` (M0, ADR 0091): the state, a backup now, and a failure in the answer."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_backups_none_then_one_after_back_up_now(client: TestClient) -> None:
    first = client.get("/api/backups").json()
    assert first["backups"] == []
    assert first["warning"] is None  # no warning before the first backup
    assert first["folder"].endswith("backups")

    client.get("/api/layouts")  # app.db exists from the start
    made = client.post("/api/backups").json()
    assert made["warning"] is None
    assert [b["kind"] for b in made["backups"]] == ["app"]
    assert made["backups"][0]["name"].startswith("app-")
    assert made["backups"][0]["size"] > 0
    assert client.get("/api/backups").json()["backups"] == made["backups"]
