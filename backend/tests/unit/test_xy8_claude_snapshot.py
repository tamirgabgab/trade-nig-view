"""The six Claude tasks before XY8 and XY9 (ADR 0180): each task's plan under the default
settings, the exact request ``claude.call`` sends for it, and the estimated cost of fixed tokens on
every model. The chat adds a task and a client beside them; none of this may change.

Recorded once with ``XY8_RECORD=1`` (``tests/fixtures/xy8_claude_before.json``)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, get_args

import anthropic
import httpx2

from app.assistant.claude import MODELS, Turn, call, cost_of
from app.assistant.meter import Ledger
from app.models.settings import AppSettings, ClaudeTaskId
from tests.conftest import FIXTURES_DIR

SNAPSHOT = FIXTURES_DIR / "xy8_claude_before.json"
TASKS = ("translate", "ideas", "research", "leaderboard", "reviews", "why")
TOKENS = (1_234, 567, 8_910, 1_112)
ANSWER = {
    "id": "msg_snapshot",
    "type": "message",
    "role": "assistant",
    "model": "claude-opus-5-5",
    "content": [{"type": "text", "text": "{}"}],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_read_input_tokens": 0,
        "cache_creation_input_tokens": 0,
    },
}


def _record(tmp_path: Path) -> dict[str, Any]:
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(200, json=ANSWER)

    client = anthropic.Anthropic(
        api_key="sk-ant-snapshot-0123456789",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )
    ledger = Ledger(tmp_path / "app.db", AppSettings)
    out: dict[str, Any] = {"tasks": {}, "costs": {}}
    try:
        for task in TASKS:
            plan = ledger.plan(task)  # pyright: ignore[reportArgumentType] - a ClaudeTaskId
            turns = [Turn(role="user", text=f"A {task} prompt")]
            system: list[Any] = [{"type": "text", "text": f"The {task} system prompt"}]
            schema = None if task == "why" else {"type": "object"}
            call(client, plan, system, turns, schema, [])
            out["tasks"][task] = {
                "model": plan.model,
                "effort": plan.effort,
                "max_tokens": plan.max_tokens,
                "request": json.loads(sent[-1].content),
                "path": sent[-1].url.path,
                "beta": sent[-1].headers.get("anthropic-beta"),
            }
    finally:
        ledger.close()
        client.close()
    for model in MODELS:
        out["costs"][model] = cost_of(model, TOKENS)
    return out


def test_the_six_tasks_are_as_before(tmp_path: Path) -> None:
    assert set(TASKS) <= set(get_args(ClaudeTaskId))
    now = _record(tmp_path)
    if os.environ.get("XY8_RECORD"):
        SNAPSHOT.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n", "utf-8")
    assert now == json.loads(SNAPSHOT.read_text("utf-8"))
