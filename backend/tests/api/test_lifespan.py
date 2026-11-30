"""The app closes what it opened when it stops (V0-1, ADR 0056)."""

from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_stopping_the_app_closes_its_stores(settings: Settings) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get("/api/layouts").status_code == 200
    for name in ("layouts", "trials", "leaderboard", "practice"):
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            getattr(app.state, name).get("x")
