"""Telegram's recorded answers (``fixtures/telegram_answers.json``) behind an ``httpx2`` mock
transport (NT1): the tests never reach the network."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2

from app.data.ratelimit import TokenBucket
from app.notify.telegram import Telegram

ANSWERS: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "telegram_answers.json").read_text()
)
TOKEN = "7000000001:AAHk-fake_secret_part_0123456789abcd"  # noqa: S105 - a token's shape only
CHAT = "111222333"


class FakeTelegram:
    """Answers each call with the next named answer (or what a step returns); keeps the calls."""

    def __init__(self, *steps: str | Callable[[httpx2.Request], httpx2.Response]) -> None:
        self.steps = list(steps)
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.delivered: list[str] = []  # the texts Telegram accepted

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        body = json.loads(request.content or b"{}")
        self.calls.append((method, body))
        step = self.steps.pop(0) if len(self.steps) > 1 else self.steps[0]
        if callable(step):
            return step(request)
        answer = ANSWERS[step]
        if method == "sendMessage" and answer["status"] == 200:
            self.delivered.append(body["text"])
        return httpx2.Response(answer["status"], json=answer["body"])

    def client(self, token: str = TOKEN, chat: str = CHAT) -> Telegram:
        return Telegram(
            token,
            chat,
            http=httpx2.Client(transport=httpx2.MockTransport(self)),
            bucket=TokenBucket(rate=1e9, capacity=1e9),
        )

    def texts(self) -> list[str]:
        return [body["text"] for method, body in self.calls if method == "sendMessage"]
