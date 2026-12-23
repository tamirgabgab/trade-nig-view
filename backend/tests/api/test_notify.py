"""``/api/notify`` (NT1, ADR 0162): Telegram's state and the test message, never a secret."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.models.settings import AppSettings
from app.notify.service import Notifier, Outbox
from tests.fake_telegram import CHAT, TOKEN, FakeTelegram


def test_offline_nothing_leaves_and_the_state_says_why(client: TestClient) -> None:
    state = client.get("/api/notify").json()
    assert state["state"] == "offline"
    assert state["configured"] is False
    refused = client.post("/api/notify/test")
    assert refused.status_code == 422
    assert refused.headers["content-type"] == "application/problem+json"
    assert "OFFLINE" in refused.json()["detail"]


def test_a_title_names_a_symbol_as_the_universe_does(client: TestClient) -> None:
    app = client.app
    assert isinstance(app, FastAPI)
    name = app.state.notifier._name
    assert (name("^IDX"), name("GONE")) == ("IDX", "GONE")  # unknown: its ticker, no error


def test_a_test_message_and_a_refusal_without_the_secrets(
    client: TestClient, tmp_path: Path
) -> None:
    fake = FakeTelegram("send_ok", "blocked")
    app = client.app
    assert isinstance(app, FastAPI)
    app.state.notifier = Notifier(Outbox(tmp_path / "app.db"), fake.client(), settings=AppSettings)
    assert client.post("/api/notify/test").status_code == 204
    assert "test message" in fake.delivered[0]
    refused = client.post("/api/notify/test")
    assert refused.status_code == 502
    state = client.get("/api/notify")
    assert state.json()["state"] == "error"
    for text in (refused.text, state.text):
        assert TOKEN not in text
        assert CHAT not in text
