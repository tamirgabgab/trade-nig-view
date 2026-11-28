"""``/api/ideas`` (C3, ADR 0043) on the synthetic e2e universe with a mocked Claude: each idea is
tested in sample and out of sample exactly as a backtest of those bars, Claude sees in-sample
results only (no symbol, no date), a failing idea is sent back once and then saved as failed, and
the ideas tried are counted by goal and symbol, deleted ones included."""

from __future__ import annotations

import json
import re
from typing import Any, cast

import anthropic
import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import ideas as ideas_api
from app.api import strategies
from app.backtest.examples import EXAMPLES
from app.errors import DataUnavailableError
from app.storage.documents import DocumentStore
from tests.api.test_assistant import KEY, Claude, message

CROSS = next(s for n, s in EXAMPLES.items() if "MA 20/50" in n).model_dump(mode="json")
GOAL = "A calmer trend strategy: fewer trades, smaller drawdowns"


def idea(name: str, length: int = 14, indicator: str = "rsi") -> dict[str, Any]:
    """RSI(length) below 30 to enter long, above 70 to leave."""
    rsi = {"indicator": 0, "output": "rsi"}
    return {
        "name": name,
        "summary": f"Buy when RSI({length}) is below 30, sell above 70.",
        "why": "Buys dips inside the trend.",
        "risks": ["A long fall keeps it below 30."],
        "rules": {
            "profile": "position",
            "indicators": [{"id": indicator, "params": [{"name": "length", "value": length}]}],
            "long": {
                "entry": [[{"left": rsi, "op": "lt", "right": {"value": 30}}]],
                "exit": [[{"left": rsi, "op": "gt", "right": {"value": 70}}]],
            },
        },
    }


def ideas(*items: dict[str, Any]) -> dict[str, Any]:
    return message({"ideas": list(items)})


THREE = ideas(idea("RSI 14"), idea("RSI 10", 10), idea("RSI 20", 20))


@pytest.fixture
def claude(api: TestClient) -> Claude:
    mock = Claude()
    api.app.state.claude = anthropic.Anthropic(  # type: ignore[attr-defined]
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(mock)),
    )
    return mock


def propose(api: TestClient, **body: Any) -> dict[str, Any]:
    request = {"goal": GOAL, "symbol": "AAPL", "profile": "position"} | body
    r = api.post("/api/ideas/propose", json=request)
    assert r.status_code == 200, r.text
    return r.json()


def backtest(api: TestClient, strategy: dict[str, Any], **body: Any) -> dict[str, Any]:
    r = api.post("/api/backtest", json={"symbol": "AAPL", "strategy": strategy} | body)
    assert r.status_code == 200, r.text
    return r.json()


def test_each_idea_is_a_backtest_in_sample_and_out_of_sample(
    api: TestClient, claude: Claude
) -> None:
    claude.answer(THREE)
    named = CROSS | {"description": "Buy AAPL on the cross, as from 2015-01-02"}
    body = propose(api, base=named, count=3)
    assert [i["idea"]["name"] for i in body["ideas"]] == ["RSI 14", "RSI 10", "RSI 20"]
    assert {i["tried"] for i in body["ideas"]} == {3}
    first = body["ideas"][0]["idea"]
    split = first["split"]
    assert split["in_sample_bars"] * 30 // 70 in range(
        split["out_of_sample_bars"] - 2, split["out_of_sample_bars"] + 2
    )
    # In sample: a backtest up to the day before the split (no later bar is even loaded).
    inside = backtest(api, first["strategy"], until=split["in_sample_until"])
    assert inside["bars"] == split["in_sample_bars"]
    assert first["in_sample"] == {
        "strategy": inside["strategy"],
        "buy_and_hold": inside["buy_and_hold"],
    }
    # Out of sample: a backtest from the split on the whole history.
    outside = backtest(api, first["strategy"], start=split["split"])
    assert outside["bars"] == split["out_of_sample_bars"]
    assert first["out_of_sample"] == {
        "strategy": outside["strategy"],
        "buy_and_hold": outside["buy_and_hold"],
    }
    assert first["error"] is None
    assert (first["symbol"], first["interval"], first["model"]) == ("AAPL", "1D", "claude-opus-5-5")

    # What Claude was sent: in-sample results only, and neither the market nor any date.
    sent = claude.body()
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert "out of sample" not in sent["system"][0]["text"].lower()  # only "the last 30 %"
    text = sent["messages"][0]["content"]
    facts = json.loads(text)
    assert set(facts) == {
        "goal",
        "ideas",
        "profile",
        "interval",
        "in_sample_bars",
        "buy_and_hold_in_sample",
        "strategy",
        "strategy_in_sample",
    }
    assert facts["goal"] == GOAL
    assert facts["in_sample_bars"] == split["in_sample_bars"]
    assert facts["buy_and_hold_in_sample"] == inside["buy_and_hold"]
    assert facts["strategy"] == {k: v for k, v in CROSS.items() if k != "description"}
    base = backtest(api, CROSS, until=split["in_sample_until"])
    assert facts["strategy_in_sample"] == base["strategy"]
    assert "AAPL" not in text
    assert re.search(r"\d{4}-\d{2}-\d{2}", text) is None
    for number in (outside["strategy"]["total_return"], outside["buy_and_hold"]["total_return"]):
        assert json.dumps(number) not in text

    listed = api.get("/api/ideas").json()
    assert [i["idea"]["name"] for i in listed] == ["RSI 14", "RSI 10", "RSI 20"]
    assert listed[0] == body["ideas"][0]


def test_a_failing_idea_goes_back_once_then_is_saved_as_failed(
    api: TestClient, claude: Claude
) -> None:
    bad = idea("Nothing", indicator="no_such_indicator")
    claude.answer(ideas(idea("RSI 14"), bad, idea("RSI 20", 20)))
    claude.answer(ideas(idea("RSI 14"), bad, idea("RSI 20", 20)))
    body = propose(api)
    repair = claude.body()["messages"][-1]["content"]
    assert repair.startswith("The app rejected this answer")
    assert "ideas[1] (Nothing)" in repair
    assert "ideas[0]" not in repair
    failed = body["ideas"][1]
    assert failed["idea"]["strategy"] is None
    assert "no_such_indicator" in failed["idea"]["error"]
    assert failed["idea"]["in_sample"] is None
    assert failed["tried"] == 3  # counted all the same
    assert body["usage"]["calls"] == 2
    assert len(api.get("/api/ideas").json()) == 3


def test_a_wrong_count_goes_back(api: TestClient, claude: Claude) -> None:
    claude.answer(ideas(idea("RSI 14")), THREE)
    body = propose(api)
    assert "give exactly 3 (there were 1)" in claude.body()["messages"][-1]["content"]
    assert len(body["ideas"]) == 3
    assert {i["tried"] for i in body["ideas"]} == {3}  # the first answer's idea came back as is


def test_ideas_the_corrected_answer_dropped_are_counted(api: TestClient, claude: Claude) -> None:
    bad = idea("Nothing", indicator="no_such_indicator")
    claude.answer(ideas(idea("RSI 14"), bad, idea("RSI 20", 20)))
    claude.answer(ideas(idea("RSI 14"), idea("RSI 10", 10), idea("RSI 20", 20), idea("RSI 5", 5)))
    body = propose(api)
    assert [i["idea"]["name"] for i in body["ideas"]] == ["RSI 14", "RSI 10", "RSI 20", "RSI 5"]
    assert {i["tried"] for i in body["ideas"]} == {5}  # and "Nothing", hidden
    assert len(api.get("/api/ideas").json()) == 4


def test_claude_never_reads_the_symbol_or_a_date_in_an_error(
    api: TestClient, claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = ideas_api.signals_of

    def signals_of(strategy: Any, source: Any, files: Any) -> Any:
        length = strategy.indicators[0].params.get("length") if strategy.indicators else None
        if length == 99:
            raise DataUnavailableError("No 1h data for AAPL: nothing since 2015-01-02")
        if length == 77:
            raise RuntimeError("the indicator did not compute")  # not a ChartLabError: no 500
        return real(strategy, source, files)

    monkeypatch.setattr(ideas_api, "signals_of", signals_of)
    answer = ideas(idea("RSI 14"), idea("Hourly", 99), idea("Broken", 77))
    claude.answer(answer, answer)
    body = propose(api)
    repair = claude.body()["messages"][-1]["content"]
    assert "No 1h data for <symbol>: nothing since <date>" in repair
    assert "AAPL" not in repair
    assert "the indicator did not compute" in repair
    errors = [i["idea"]["error"] for i in body["ideas"]]
    assert errors == [
        None,
        "No 1h data for AAPL: nothing since 2015-01-02",
        "the indicator did not compute",
    ]


def test_a_long_history_trades_the_same_bars_in_sample(
    api: TestClient, claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(strategies, "HISTORY_LIMIT", 1_000)  # each load keeps its newest 1,000
    claude.answer(THREE)
    first = propose(api)["ideas"][0]["idea"]
    split = first["split"]
    assert split["in_sample_bars"] + split["out_of_sample_bars"] == 1_000
    inside = backtest(api, first["strategy"], start=split["first"], until=split["in_sample_until"])
    assert inside["bars"] == split["in_sample_bars"]
    assert first["in_sample"]["strategy"] == inside["strategy"]
    assert first["in_sample"]["buy_and_hold"] == inside["buy_and_hold"]


def test_the_newest_request_first_in_claudes_order(api: TestClient, claude: Claude) -> None:
    claude.answer(THREE)
    saved = propose(api)["ideas"][0]["idea"]
    store = cast("DocumentStore", cast("FastAPI", api.app).state.ideas)
    for name in ("20300101000001-1-bbbbbb", "20300101000002-0-cccccc", "20300101000001-0-aaaaaa"):
        store.put(name, 0, {"schema_version": 1, "idea": saved})
    ids = [i["id"] for i in api.get("/api/ideas").json()]
    assert ids[:3] == [
        "20300101000002-0-cccccc",
        "20300101000001-0-aaaaaa",
        "20300101000001-1-bbbbbb",
    ]


def test_the_ideas_tried_by_goal_and_symbol_keep_the_deleted(
    api: TestClient, claude: Claude
) -> None:
    claude.answer(THREE, THREE, THREE)
    first = propose(api)["ideas"]
    second = propose(api, goal=f"  {GOAL.upper()} ")["ideas"]  # the same goal
    assert {i["tried"] for i in second} == {6}
    other = propose(api, goal="Something else")["ideas"]
    assert {i["tried"] for i in other} == {3}

    gone = first[0]
    r = api.delete(f"/api/ideas/{gone['id']}", params={"revision": gone["revision"]})
    assert r.status_code == 204
    listed = api.get("/api/ideas").json()
    assert gone["id"] not in [i["id"] for i in listed]
    assert len(listed) == 8
    assert {i["tried"] for i in listed if i["idea"]["goal"] != "Something else"} == {6}

    again = api.delete(f"/api/ideas/{gone['id']}", params={"revision": gone["revision"]})
    assert (again.status_code, again.json()["code"]) == (404, "idea_not_found")
    stale = api.delete(f"/api/ideas/{first[1]['id']}", params={"revision": 7})
    assert stale.status_code == 409


def test_without_a_key_there_are_no_ideas(api: TestClient) -> None:
    api.app.state.claude = None  # type: ignore[attr-defined]
    r = api.post("/api/ideas/propose", json={"goal": GOAL, "symbol": "AAPL", "profile": "position"})
    assert (r.status_code, r.json()["code"]) == (503, "claude_not_configured")


def test_the_base_must_be_of_the_profile(api: TestClient, claude: Claude) -> None:
    body = {"goal": GOAL, "symbol": "AAPL", "profile": "swing", "base": CROSS}
    assert api.post("/api/ideas/propose", json=body).status_code == 422
    assert claude.requests == []
