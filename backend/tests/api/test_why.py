"""A ticket explained by Claude (AG7, ADR 0098): only the card's facts are sent, every number in
the answer is one of them, an explanation is kept, and the guard holds back a key, a ``.env`` path
or a holdout field. Claude is the real client on a mocked transport (``test_assistant``)."""

from __future__ import annotations

import json
from typing import Any

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from app.assistant.claude import ClaudeGuardError, guard
from app.assistant.why import check_placeholders
from app.config import REPO_ROOT
from tests.api.test_assistant import KEY, Claude, message

URL = "/api/recommendations/position/why"
SECRET = "alpaca-secret-0123456789"  # noqa: S105 - a fake, for the guard


def ticket(**change: Any) -> dict[str, Any]:
    """A buy with its stop, target, size, forecast, news and evidence; a holdout and a filter."""
    out: dict[str, Any] = {
        "symbol": "AAPL",
        "name": "Apple Inc.",
        "action": "buy",
        "side": 1,
        "reason": "",
        "time": "2026-11-13",
        "close": 231.5,
        "in_sample": False,
        "provisional": False,
        "order": {
            "kind": "market",
            "price": None,
            "limit": None,
            "time_in_force": None,
            "bars": None,
            "placed": "2026-11-13",
            "waiting": False,
        },
        "reference": 231.5,
        "exits": {
            "stop": 220.0,
            "target": 250.0,
            "second_target": None,
            "first_share": None,
            "trailing": None,
            "break_even": None,
            "time_stop_bars": 20,
        },
        "size": {"capital": 20_000.0, "units": 40.0, "value": 9260.0, "risk": 460.0},
        "unsized": False,
        "held": None,
        "forecast": {"horizon": 5, "p_up": 57.3, "expected": 0.42},
        "expected_value": 0.31,
        "regime": "trend",
        "volatility_percentile": 44.0,
        "news": {"count": 3.0, "unusual": False, "ratio": 1.1},
        "evidence": {
            "symbol": "AAPL",
            "deflated_sharpe": 0.81,
            "trials": 180,
            "beat": True,
            "track_bars": 1200,
            "min_track_bars": 900.0,
            "bars_per_year": 252.0,
            "holdout_return": 0.1234567,
            "holdout_hold_return": 0.0987654,
        },
        "filter": {"status": "ready", "take": True, "p": 0.6543219, "model": "gam", "epv": 12.0},
    }
    return out | change


GOOD = "The model buys: {p_up} for up over {horizon} bars, a stop at {stop}. The record is short."


def why(text: str) -> dict[str, Any]:
    return message({"text": text})


@pytest.fixture
def claude(api: TestClient) -> Claude:
    mock = Claude()
    api.app.state.claude = anthropic.Anthropic(  # type: ignore[attr-defined]
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(mock)),
    )
    api.app.state.secrets = (SECRET,)  # type: ignore[attr-defined]
    return mock


def explain(api: TestClient, **change: Any) -> httpx2.Response:
    return api.post(URL, json={"board_model": "Position — v1", "ticket": ticket(**change)})


def test_only_the_card_s_facts_are_sent_and_the_answer_is_kept(
    api: TestClient, claude: Claude
) -> None:
    claude.answer(why(GOOD))
    r = explain(api)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["text"] == GOOD
    assert out["facts"]["p_up"] == 57.3
    assert out["usage"]["calls"] == 1
    sent = json.dumps(claude.body())
    for never in ("AAPL", "Apple", "2026", "holdout", "0.12345", "0.65432", "P(earn)"):
        assert never not in sent, never
    facts = json.loads(claude.body()["messages"][0]["content"])
    assert set(facts) >= {"p_up", "stop", "deflated_sharpe", "regime", "units"}
    assert "symbol" not in facts
    assert "filter" not in facts

    # Kept: read back without a call (the queue is empty: a call would fail)
    again = explain(api)
    assert again.json() == out
    params = {"board_model": "Position — v1", "symbol": "AAPL", "time": "2026-11-13"}
    assert api.get(URL, params=params | {"action": "buy"}).json() == out
    assert api.get(URL, params=params | {"action": "close"}).json() is None


def test_a_digit_or_an_unknown_fact_is_sent_back_once(api: TestClient, claude: Claude) -> None:
    claude.answer(why("It is up 57 % of the time."), why(GOOD))
    r = explain(api)
    assert r.status_code == 200, r.text
    assert r.json()["usage"]["calls"] == 2
    assert "a digit outside a placeholder" in json.dumps(claude.body(1))

    claude.answer(why("The {sharpe} is high."), why("Ten {holdout_return}."))
    r = explain(api, time="2026-11-16")
    assert r.status_code == 422
    assert "is not one of the facts" in r.json()["detail"]


@pytest.mark.parametrize(
    ("answer", "says"),
    [
        (message({"text": ""}, stop="refusal"), "declined"),
        (message({"text": "The model bu"}, stop="max_tokens"), "cut off"),
    ],
)
def test_a_refusal_or_a_cut_off_answer_is_422(
    api: TestClient, claude: Claude, answer: dict[str, Any], says: str
) -> None:
    claude.answer(answer)
    r = explain(api)
    assert r.status_code == 422
    assert says in r.json()["detail"]
    params = {"board_model": "Position — v1", "symbol": "AAPL", "time": "2026-11-13"}
    assert api.get(URL, params=params | {"action": "buy"}).json() is None  # nothing kept


def test_without_claude_a_clear_503(api: TestClient) -> None:
    api.app.state.claude = None  # type: ignore[attr-defined]
    r = explain(api)
    assert r.status_code == 503
    assert "ANTHROPIC_API_KEY" in r.json()["detail"]


@pytest.mark.parametrize(
    "leak", [SECRET, KEY, "sk-ant-api03-abcdefghijklmnop", "see C:\\chartlab\\.env", "./.env"]
)
def test_the_guard_holds_back_a_key_or_a_dot_env_path(
    api: TestClient, claude: Claude, leak: str
) -> None:
    r = explain(api, regime=None, order=None, reason=leak, action="close")
    assert r.status_code == 500
    assert r.json()["code"] == "claude_guard"
    assert leak not in r.text  # the error does not repeat it
    assert claude.requests == []  # nothing was sent


def test_the_guard_unit() -> None:
    guard('{"p_up": 57.3, "environment": "x", "a.env.b": 1}', ["secret"])
    with pytest.raises(ClaudeGuardError, match="holdout"):
        guard('{"holdout_return": 0.1}', [], holdout=True)
    guard('{"holdout_return": 0.1}', [])  # C1 to C3 may name a holdout: they see no result
    with pytest.raises(ClaudeGuardError, match="a key"):
        guard("my secret here", ["secret"])
    guard("# config read from .env", [])  # a strategy's words (C1 to C3) may name the file
    with pytest.raises(ClaudeGuardError, match=r"\.env"):
        guard(f"see {REPO_ROOT / '.env'}", [])  # ...but never its path


def test_a_provisional_bar_or_changed_facts_are_explained_again(
    api: TestClient, claude: Claude
) -> None:
    claude.answer(why(GOOD))
    claude.answer(why(GOOD))
    assert explain(api, provisional=True).status_code == 200
    assert explain(api, provisional=True).status_code == 200  # not kept: made again
    params = {"board_model": "Position — v1", "symbol": "AAPL", "time": "2026-11-13"}
    assert api.get(URL, params=params | {"action": "buy"}).json() is None
    claude.answer(why(GOOD))
    claude.answer(why(GOOD))
    first = explain(api).json()
    later = explain(api, close=228.0).json()  # the same ticket, the card's numbers changed
    assert later["facts"]["close"] == 228.0
    assert later["made_at"] >= first["made_at"]
    assert len(claude.requests) == 4
    assert api.get(URL, params=params | {"action": "buy"}).json() == later


def test_placeholders() -> None:
    facts = {"p_up": 57.3, "stop": 220.0}
    assert check_placeholders("Up {p_up}, stop {stop}.", facts) == "Up {p_up}, stop {stop}."
    for bad in ("", "x" * 2_001, "Up {p_down}", "Up 5 {p_up}", "{p_up}1", "Top ten" + "1"):
        with pytest.raises(ValueError, match="text"):
            check_placeholders(bad, facts)
