"""The strategy assistant (C1, ADR 0039): the real ``anthropic`` client on a mocked transport, so
the SDK's own request and parsing run, and no socket is opened."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from app.backtest.python_loader import PythonStrategies, PythonStrategyError
from app.main import create_app
from tests.api.conftest import E2E_DATA
from tests.conftest import IsolatedSettings

KEY = "sk-ant-test-0123456789-secret"
ERROR = {"type": "error", "error": {"type": "api_error", "message": "x"}}


def rules(**override: Any) -> dict[str, Any]:
    """RSI(14) below 30 to enter long, above 70 to leave, on AAPL's daily bars."""
    rsi = {"indicator": 0, "output": "rsi"}
    draft: dict[str, Any] = {
        "understood": "קנייה כשה-RSI מתחת ל-30, יציאה מעל 70",
        "assumptions": ["RSI of 14 bars", "the Position profile"],
        "questions": [],
        "name": "RSI 30/70",
        "rules": {
            "profile": "position",
            "indicators": [{"id": "rsi", "params": [{"name": "length", "value": 14}]}],
            "long": {
                "entry": [[{"left": rsi, "op": "lt", "right": {"value": 30}}]],
                "exit": [[{"left": rsi, "op": "gt", "right": {"value": 70}}]],
            },
        },
        "python": None,
        "run": {"symbol": "aapl", "interval": "1D", "start": "2015-01-01", "end": None},
    }
    return draft | override


def message(
    answer: dict[str, Any] | None = None, stop: str = "end_turn", **extra: Any
) -> dict[str, Any]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": json.dumps(answer or rules())},
        ],
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {
            "input_tokens": 100,
            "output_tokens": 50,
            "cache_read_input_tokens": 3000,
            "cache_creation_input_tokens": 0,
        },
        **extra,
    }


class Claude:
    """Answers each request with the next queued response, and keeps the requests."""

    def __init__(self) -> None:
        self.queue: list[httpx2.Response | Exception] = []
        self.requests: list[httpx2.Request] = []

    def answer(self, *bodies: dict[str, Any]) -> None:
        self.queue += [httpx2.Response(200, json=b) for b in bodies]

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        nxt = self.queue.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt

    def body(self, i: int = -1) -> dict[str, Any]:
        return json.loads(self.requests[i].content)


@pytest.fixture
def claude() -> Claude:
    return Claude()


@pytest.fixture
def api(tmp_path: Path, claude: Claude) -> Iterator[TestClient]:
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
        strategies_dir=tmp_path / "strategies",
        anthropic_api_key=None,
    )
    app = create_app(settings)
    app.state.claude = anthropic.Anthropic(
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(claude)),
    )
    with TestClient(app) as client:
        yield client


def ask(api: TestClient, **body: Any) -> httpx2.Response:
    request = {"text": "תקנה כשה-RSI מתחת ל-30", "symbol": "AAPL", "interval": "1D"} | body
    return api.post("/api/assistant/translate", json=request)


def test_without_a_key_the_feature_is_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")  # as in .env.example
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
    )
    with TestClient(create_app(settings)) as client:
        info = client.get("/api/assistant").json()
        assert info["enabled"] is False
        assert [m["id"] for m in info["models"]] == [
            "claude-opus-5-5",
            "claude-sonnet-5-5",
            "claude-haiku-5-5",
        ]
        r = client.post("/api/assistant/translate", json={"text": "buy low"})
        assert r.status_code == 503
        assert r.json()["code"] == "claude_not_configured"
        assert "ANTHROPIC_API_KEY" in r.json()["detail"]


def test_a_text_becomes_rules(api: TestClient, claude: Claude) -> None:
    claude.answer(message())
    assert api.get("/api/assistant").json()["enabled"] is True
    r = ask(api)
    assert r.status_code == 200, r.text
    body = r.json()
    t = body["translation"]
    assert t["strategy"]["indicators"] == [
        {"id": "rsi", "params": {"length": 14}, "interval": None}
    ]
    assert t["strategy"]["long"]["entry"][0][0]["right"]["value"] == 30
    assert t["run"] == {"symbol": "AAPL", "interval": "1D", "start": "2015-01-01", "end": None}
    assert t["understood"].startswith("קנייה")  # the user's language
    assert t["python"] is None
    # 100 in at $4, 50 out at $20 and 3,000 cache reads at $0.20 a million.
    assert body["usage"] == {
        "model": "claude-opus-5-5",
        "calls": 1,
        "input_tokens": 100,
        "output_tokens": 50,
        "cache_read_tokens": 3000,
        "cache_write_tokens": 0,
        "cost_usd": pytest.approx(0.002),
        # What it used (DEF7): Settings > Claude's defaults.
        "task": "translate",
        "effort": "medium",
        "max_tokens": 16_000,
    }
    user, assistant = body["history"]
    assert user["role"] == "user"
    assert user["text"].startswith("תקנה כשה-RSI")
    assert "The chart shows AAPL" in user["text"]
    assert "Today is" in user["text"]
    assert json.loads(assistant["text"]) == rules()

    # What was sent: the model, the effort, the schema, the cached prompt, the key in its header.
    (request,) = claude.requests
    sent = claude.body()
    assert sent["model"] == "claude-opus-5-5"
    assert sent["max_tokens"] == 16_000
    assert sent["thinking"] == {"type": "adaptive"}
    assert sent["output_config"]["effort"] == "medium"
    assert sent["output_config"]["format"]["type"] == "json_schema"
    (system,) = sent["system"]  # the guide and the symbols, cached as one block
    assert system["cache_control"] == {"type": "ephemeral"}
    assert "rsi (Relative Strength Index)" in system["text"]
    assert "- AAPL: AAPL" in system["text"]
    assert sent["cache_control"] == {"type": "ephemeral"}  # the conversation, on a correction
    assert sent["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in request.headers["anthropic-beta"]
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert KEY not in request.content.decode()  # the key only in its header
    assert [m["role"] for m in sent["messages"]] == ["user"]


def test_haiku_has_no_fallback_and_the_effort_is_the_users(api: TestClient, claude: Claude) -> None:
    claude.answer(message())
    assert ask(api, model="claude-haiku-5-5", effort="low").status_code == 200
    sent = claude.body()
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["output_config"]["effort"] == "low"
    assert "fallbacks" not in sent
    assert "server-side-fallback" not in claude.requests[0].headers.get("anthropic-beta", "")


def test_a_rejected_answer_is_sent_back_once(api: TestClient, claude: Claude) -> None:
    bad = rules()
    bad["rules"]["long"]["entry_fill"] = "open"  # on a price rule: only the calendar may
    claude.answer(message(bad), message())
    r = ask(api)
    assert r.status_code == 200, r.text
    first, second = (claude.body(i)["messages"] for i in (0, 1))
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    assert second[0] == first[0]
    assert json.loads(second[1]["content"]) == bad
    assert "rejected" in second[2]["content"]
    assert "calendar only" in second[2]["content"]
    body = r.json()
    assert body["usage"]["calls"] == 2
    assert body["usage"]["input_tokens"] == 200
    assert len(body["history"]) == 2  # the corrected answer, not the rejected one
    assert json.loads(body["history"][1]["text"]) == rules()


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"run": {"symbol": "TSLA", "interval": None, "start": None, "end": None}}, "TSLA"),
        ({"run": {"symbol": None, "interval": "1h", "start": None, "end": None}}, "1h"),
        ({"rules": None}, "exactly one"),
    ],
)
def test_two_rejected_answers_are_an_error(
    api: TestClient, claude: Claude, change: dict[str, Any], says: str
) -> None:
    claude.answer(message(rules(**change)), message(rules(**change)))
    r = ask(api)
    assert r.status_code == 422
    assert r.json()["code"] == "claude_answer"
    assert says in r.json()["detail"]
    assert len(claude.requests) == 2


def test_a_correction_continues_the_conversation(api: TestClient, claude: Claude) -> None:
    claude.answer(message(), message(rules(name="RSI 25/75")))
    history = ask(api).json()["history"]
    r = ask(api, text="לא, תשתמש ב-25 וב-75", history=history, model="claude-sonnet-5-5")
    assert r.status_code == 200
    sent = claude.body()["messages"]
    assert [m["content"] for m in sent[:2]] == [t["text"] for t in history]
    assert sent[2]["content"].startswith("לא, תשתמש")
    assert len(r.json()["history"]) == 4
    assert r.json()["translation"]["name"] == "RSI 25-75"  # a name it can be saved under (V4)
    bad = ask(api, history=history[:1])  # must end with an answer
    assert bad.status_code == 422


def test_a_user_turn_in_the_history_keeps_the_texts_limit(api: TestClient) -> None:
    # A text is at most 4,000 characters; the history carried 200,000 in a user turn (V4).
    long = [{"role": "user", "text": "x" * 6_000}, {"role": "assistant", "text": "{}"}]
    r = ask(api, history=long)
    assert r.status_code == 422
    assert "5000 characters" in r.text


def test_a_refusal_and_a_cut_off_answer(api: TestClient, claude: Claude) -> None:
    claude.answer(
        message(
            stop="refusal",
            stop_details={"type": "refusal", "category": None, "explanation": "not this"},
        ),
        message(stop="max_tokens"),
    )
    refused = ask(api)
    assert refused.status_code == 422
    assert "declined" in refused.json()["detail"]
    assert "not this" in refused.json()["detail"]
    cut = ask(api)
    assert cut.status_code == 422
    assert "cut off" in cut.json()["detail"]


@pytest.mark.parametrize(
    ("response", "status", "code"),
    [
        (httpx2.Response(401, json=ERROR), 502, "claude_key_rejected"),
        (httpx2.Response(429, json=ERROR), 429, "claude_rate_limited"),
        (httpx2.Response(529, json=ERROR), 502, "claude_unavailable"),
        (httpx2.ConnectError("no route"), 502, "claude_unavailable"),
    ],
)  # fmt: skip
def test_api_errors_are_problems_without_the_key(
    api: TestClient, claude: Claude, response: httpx2.Response | Exception, status: int, code: str
) -> None:
    claude.queue.append(response)
    r = ask(api)
    assert (r.status_code, r.json()["code"]) == (status, code)
    assert KEY not in r.text


def test_the_key_is_never_logged(
    api: TestClient, claude: Claude, caplog: pytest.LogCaptureFixture
) -> None:
    claude.answer(message())
    with caplog.at_level(logging.DEBUG):
        assert ask(api).status_code == 200
    assert caplog.records  # the SDK logs its request at DEBUG
    assert KEY not in caplog.text


def test_a_python_file_is_proposed_and_saved_only_when_confirmed(
    api: TestClient, claude: Claude, tmp_path: Path
) -> None:
    code = (
        "import numpy as np\n\n"
        "def signals(bars, params, ind):\n"
        "    up = bars.close > np.roll(bars.close, 1)\n"
        "    return {'long_entry': up}\n"
    )
    python = {"module": "up_days", "profile": "position", "code": code}
    claude.answer(message(rules(rules=None, python=python)))
    t = ask(api).json()["translation"]
    assert (t["strategy"], t["python"]) == (None, python)
    folder = tmp_path / "strategies"
    assert not folder.exists()  # proposed, not saved

    save = {"module": "up_days", "code": code}
    assert api.post("/api/strategies/python", json=save).status_code == 422  # not confirmed
    assert api.post("/api/strategies/python", json=save | {"confirmed": True}).status_code == 201
    assert (folder / "up_days.py").read_text(encoding="utf-8") == code
    listed = api.get("/api/strategies").json()["python"]
    assert [p["module"] for p in listed if not p["builtin"]] == ["up_days"]
    builtin = {"module": "daily_close_high", "code": code, "confirmed": True}
    taken = api.post("/api/strategies/python", json=builtin)
    assert (taken.status_code, taken.json()["code"]) == (409, "python_strategy_exists")
    assert not (folder / "daily_close_high.py").exists()  # a built-in rule's name is not free
    again = api.post("/api/strategies/python", json=save | {"confirmed": True})
    assert (again.status_code, again.json()["code"]) == (409, "python_strategy_exists")
    assert (folder / "up_days.py").read_text(encoding="utf-8") == code  # not replaced

    broken = {"module": "broken", "code": "def signals(:\n", "confirmed": True}
    r = api.post("/api/strategies/python", json=broken)
    assert (r.status_code, r.json()["code"]) == (422, "python_strategy_error")
    assert not (folder / "broken.py").exists()
    draft = {"module": "_draft", "code": code, "confirmed": True}
    assert api.post("/api/strategies/python", json=draft).status_code == 422
    with pytest.raises(PythonStrategyError):  # the loader keeps its own rule (a path stays inside)
        PythonStrategies(folder).save("../escape", code)
    assert not (tmp_path / "escape.py").exists()


def test_a_python_proposal_that_does_not_parse_is_sent_back(
    api: TestClient, claude: Claude
) -> None:
    broken = {"module": "x", "profile": "position", "code": "def signals(:\n"}
    claude.answer(message(rules(rules=None, python=broken)), message())
    assert ask(api).status_code == 200
    assert "python.code: x.py line 1: SyntaxError" in claude.body()["messages"][2]["content"]


def test_each_call_is_priced_at_the_model_that_answered(api: TestClient, claude: Claude) -> None:
    bad = rules()
    bad["rules"]["long"]["entry_fill"] = "open"
    claude.answer(message(bad), message(model="claude-sonnet-5-5"))  # a fallback answered
    usage = ask(api).json()["usage"]
    # Opus 100 * 4 + 50 * 20 + 3000 * 0.2; Sonnet 100 * 2 + 50 * 10 + 3000 * 0.1 (a million).
    assert usage["cost_usd"] == pytest.approx((2000 + 1000) / 1e6)
    assert usage["model"] == "claude-sonnet-5-5"
    claude.answer(message(model="claude-opus-4-8"))  # no price in the app
    assert ask(api).json()["usage"]["cost_usd"] is None


def test_an_answer_without_text_and_a_long_one(api: TestClient, claude: Claude) -> None:
    thinking_only = message()
    thinking_only["content"] = thinking_only["content"][:1]
    claude.answer(thinking_only)
    r = ask(api)
    assert (r.status_code, r.json()["code"]) == (422, "claude_answer")
    code = "x = 1\n" * 15_000  # 90,000 characters
    python = {"module": "big", "profile": "position", "code": code}
    claude.answer(message(rules(rules=None, python=python)))
    r = ask(api)
    assert r.status_code == 200
    assert len(r.json()["history"][1]["text"]) > 90_000
