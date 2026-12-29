"""``/api/backups`` (M0, ADR 0091): the state, a backup now, and a failure in the answer."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.storage import sealed
from app.storage.backup import BackupService, Policy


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


def test_the_plain_second_copies_are_encrypted_on_a_click(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DH1: a 409 says why not; then the plain copies become encrypted ones."""
    monkeypatch.setattr(sealed, "_N", 1 << 4)
    service = cast("BackupService", cast("FastAPI", client.app).state.backups)
    policy = [Policy()]
    monkeypatch.setattr(service, "_policy", lambda: policy[0])
    client.get("/api/layouts")
    said = client.post("/api/backups/seal")
    assert (said.status_code, said.json()["code"]) == (409, "backups_not_sealed")
    second = tmp_path / "second"
    policy[0] = Policy(mirror=second)
    made = client.post("/api/backups").json()
    assert (made["encrypts"], made["plain"]) == (False, 1)
    assert "backup-password" in client.post("/api/backups/seal").json()["detail"]
    policy[0] = Policy(mirror=second, password="not-a-real-one")  # noqa: S106
    done = client.post("/api/backups/seal").json()
    assert (done["encrypts"], done["plain"], done["sealed"]) == (True, 0, 1)
    assert [p.suffix for p in second.iterdir()] == [".enc"]
    assert "not-a-real-one" not in client.get("/api/backups").text
