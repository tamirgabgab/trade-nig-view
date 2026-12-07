"""DEF7 (ADR 0134): Settings > Claude: each task's model and effort, the answer's length, what
each answer cost (a row in ``app.db``), the month's sum and the budget that blocks. The real SDK
on a mocked transport (``test_assistant.Claude``): no socket, no real Claude."""

# pyright: reportPrivateUsage=false
# ruff: noqa: F811 - test_assistant's fixtures (api, claude), imported and asked by name
from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import anthropic
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from app.assistant.claude import EFFORTS, MODELS, ClaudeModel, Effort, ModelId, Plan
from app.assistant.meter import Ledger
from app.models.settings import AppSettings
from tests.api.test_assistant import KEY, Claude, api, ask, claude, message  # noqa: F401  # pyright: ignore[reportUnusedImport] - fixtures


def _settings(api: TestClient, **claude: Any) -> None:
    got = api.get("/api/settings").json()
    settings = got["settings"]
    settings["claude"] |= claude
    r = api.put("/api/settings", json={"revision": got["revision"], "settings": settings})
    assert r.status_code == 200, r.text


def _usage(api: TestClient) -> Any:
    r = api.get("/api/assistant/usage")
    assert r.status_code == 200, r.text
    return r.json()


def test_an_answer_is_a_row_and_the_month_sums_it(api: TestClient, claude: Claude) -> None:
    assert _usage(api)["calls"] == 0
    claude.answer(message())
    assert ask(api).status_code == 200
    month = _usage(api)
    # 100 in at $4, 50 out at $20 and 3,000 cache reads at $0.20 a million: $0.002.
    assert month["calls"] == 1
    assert month["cost_usd"] == pytest.approx(0.002)
    assert month["at_least"] is False
    assert month["budget_usd"] is None
    assert month["blocked"] is False
    assert month["time_zone"] == "Asia/Jerusalem"
    assert [(s["key"], s["calls"]) for s in month["by_task"]] == [("translate", 1)]
    assert [s["key"] for s in month["by_model"]] == ["claude-opus-5-5"]
    assert KEY not in str(month)


def test_the_task_s_setting_fills_an_empty_choice_and_the_picker_wins(
    api: TestClient, claude: Claude
) -> None:
    _settings(api, translate={"model": "claude-haiku-5-5", "effort": "low"}, max_tokens=8_000)
    claude.answer(message(), message())
    body = ask(api).json()  # no model, no effort: the task's
    sent = claude.body()
    assert (sent["model"], sent["output_config"]["effort"], sent["max_tokens"]) == (
        "claude-haiku-5-5",
        "low",
        8_000,
    )
    assert (body["usage"]["task"], body["usage"]["effort"], body["usage"]["max_tokens"]) == (
        "translate",
        "low",
        8_000,
    )
    ask(api, model="claude-sonnet-5-5", effort="xhigh")  # the picker
    sent = claude.body()
    assert (sent["model"], sent["output_config"]["effort"]) == ("claude-sonnet-5-5", "xhigh")


def test_a_cut_off_answer_is_billed_and_counted(api: TestClient, claude: Claude) -> None:
    claude.answer(message(stop="max_tokens"))
    r = ask(api)
    assert r.status_code == 422
    assert "16,000 tokens" in r.json()["detail"]
    assert _usage(api)["calls"] == 1


def test_above_the_budget_no_call_goes(api: TestClient, claude: Claude) -> None:
    _settings(api, budget_usd=1)
    big = message()
    big["usage"] |= {"input_tokens": 250_000}  # $1 at Opus' $4 a million, and the rest
    claude.answer(big)
    assert ask(api).status_code == 200  # nothing spent yet: it goes
    month = _usage(api)
    assert month["cost_usd"] > 1
    assert month["blocked"] is True
    r = ask(api)
    assert r.status_code == 402
    assert r.json()["code"] == "claude_budget"
    assert "$1.00" in r.json()["detail"]
    assert len(claude.requests) == 1  # the second was never sent
    _settings(api, budget_usd=5)  # a higher budget: it goes again
    claude.answer(message())
    assert ask(api).status_code == 200


def test_an_unpriced_model_makes_the_sum_at_least(api: TestClient, claude: Claude) -> None:
    claude.answer(message(model="claude-unknown-9"))
    ask(api)
    month = _usage(api)
    assert month["at_least"] is True
    assert month["cost_usd"] == 0
    assert month["by_model"][0] == {
        "key": "claude-unknown-9",
        "calls": 1,
        "cost_usd": 0.0,
        "at_least": True,
    }


def test_the_settings_are_checked(api: TestClient) -> None:
    got = api.get("/api/settings").json()
    for claude_bad in ({"max_tokens": 30_000}, {"max_tokens": 1_000}, {"budget_usd": 0.5}):
        settings = got["settings"]
        bad = settings | {"claude": settings["claude"] | claude_bad}
        r = api.put("/api/settings", json={"revision": got["revision"], "settings": bad})
        assert r.status_code == 422, claude_bad
    effort = got["settings"] | {
        "claude": got["settings"]["claude"] | {"why": {"model": "claude-opus-5-5", "effort": "x"}}
    }
    assert api.put("/api/settings", json={"revision": 0, "settings": effort}).status_code == 422


# --- The month ---------------------------------------------------------------------------------


class _Message:
    def __init__(self, model: str, input_tokens: int) -> None:
        self.model, self.stop_reason = model, "end_turn"
        self.usage = type(
            "U",
            (),
            {
                "input_tokens": input_tokens,
                "output_tokens": 0,
                "cache_read_input_tokens": 0,
                "cache_creation_input_tokens": 0,
            },
        )()


def _ledger(tmp_path: Path, zone: str, at: list[float]) -> Ledger:
    settings = AppSettings.model_validate({"dates": {"time_zone": zone}})
    return Ledger(tmp_path / "app.db", lambda: settings, lambda: at[0])


def test_the_month_is_the_calendar_month_of_the_settings_zone(tmp_path: Path) -> None:
    at = [datetime(2026, 11, 30, 21, 30, tzinfo=UTC).timestamp()]  # 23:30 in Jerusalem
    ledger = _ledger(tmp_path, "Asia/Jerusalem", at)
    plan = Plan("why", meter=ledger)
    ledger.record(plan, cast(Any, _Message("claude-opus-5-5", 1_000_000)))  # $4, November
    at[0] = datetime(2026, 11, 30, 22, 30, tzinfo=UTC).timestamp()  # 00:30 on 1 December there
    assert ledger.month().month == "2026-12"
    assert ledger.month().calls == 0
    utc = _ledger(tmp_path, "exchange", at)  # no zone: UTC, still 30 November
    assert (utc.month().month, utc.month().calls, utc.month().time_zone) == ("2026-11", 1, "UTC")
    assert utc.month().cost_usd == pytest.approx(4.0)


def test_the_ledger_is_append_only(tmp_path: Path) -> None:
    ledger = _ledger(tmp_path, "UTC", [0.0])
    ledger.record(Plan("why"), cast(Any, _Message("claude-opus-5-5", 1)))
    with pytest.raises(Exception, match="append-only"):
        ledger._conn.execute("UPDATE claude_usage SET cost = 0")


# --- The prices and the efforts ----------------------------------------------------------------


def test_haiku_costs_five_times_above_a_100k_prompt() -> None:
    haiku = MODELS["claude-haiku-5-5"]
    assert haiku.cost((100_000, 0, 0, 0)) == pytest.approx(0.01)
    assert haiku.cost((100_001, 1_000, 0, 0)) == pytest.approx(5 * (100_001 * 0.1 + 500) / 1e6)
    assert haiku.cost((50_000, 0, 50_001, 0)) == pytest.approx(5 * (5_000 + 500.01) / 1e6)
    assert MODELS["claude-opus-5-5"].cost((1_000_000, 0, 0, 0)) == pytest.approx(4.0)


@given(
    st.sets(st.sampled_from(EFFORTS), min_size=1).map(
        lambda s: tuple(e for e in EFFORTS if e in s)
    ),
    st.sampled_from(EFFORTS),
)
def test_an_effort_a_model_does_not_take_goes_down_to_the_nearest(
    takes: tuple[Effort, ...], asked: Effort
) -> None:
    sent = ClaudeModel("m", False, (1.0, 1.0, 1.0, 1.0), efforts=takes).effort(asked)
    assert sent in takes
    below = [e for e in takes if EFFORTS.index(e) <= EFFORTS.index(asked)]
    assert sent == (below[-1] if below else takes[0])
    if asked in takes:
        assert sent == asked


@pytest.mark.parametrize("model", list(MODELS))
def test_the_sdk_takes_21_000_tokens_without_streaming(model: ModelId) -> None:
    """The SDK's own check (128,000 x 600 / 3,600 = 21,333 without streaming), no request."""
    from anthropic._constants import MODEL_NONSTREAMING_TOKENS  # noqa: PLC0415

    client = anthropic.Anthropic(api_key="sk-ant-test-0000000000")
    limit = MODEL_NONSTREAMING_TOKENS.get(model)
    client._calculate_nonstreaming_timeout(21_000, limit)
    with pytest.raises(ValueError, match="Streaming is required"):
        client._calculate_nonstreaming_timeout(21_334, limit)
    assert MODELS[model].efforts == EFFORTS


def test_a_document_from_before_def7_reads_today_s_values(api: TestClient) -> None:
    app = cast(FastAPI, api.app)
    store = app.state.settings_store
    store.put("app", 0, {"schema_version": 3, "appearance": {"theme": "light"}})
    got = api.get("/api/settings").json()["settings"]
    assert got["claude"] == AppSettings().claude.model_dump(mode="json")
    assert got["agents"] == AppSettings().agents.model_dump(mode="json")
    assert got["claude"]["max_tokens"] == 16_000
    assert got["claude"]["budget_usd"] is None
