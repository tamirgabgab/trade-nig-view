"""``/api/research`` (C2, ADR 0041) on the synthetic e2e universe: the research around a backtest,
the watchlist from cached bars only, saving and reopening, and Claude's explanation (a mocked
transport, no network)."""

from __future__ import annotations

import json
from typing import Any

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from app.backtest.examples import EXAMPLES
from tests.api.test_assistant import KEY, Claude

CROSS = next(s for n, s in EXAMPLES.items() if "MA 20/50" in n).model_dump(mode="json")


def research(api: TestClient, **body: Any) -> dict[str, Any]:
    request = {"symbol": "AAPL", "strategy": CROSS} | body
    r = api.post("/api/research/run", json=request)
    assert r.status_code == 200, r.text
    return r.json()


def test_the_research_around_a_backtest(api: TestClient) -> None:
    assert api.get("/api/bars", params={"symbol": "SPY", "interval": "1D"}).status_code == 200
    result = research(api, symbols=["SPY", "NVDA", "AAPL", "ZZZZ"])
    backtest = api.post("/api/backtest", json={"symbol": "AAPL", "strategy": CROSS}).json()
    s = result["strategy"]
    assert s == backtest["strategy"]  # the same run as the backtest
    assert result["bars"] == backtest["bars"]

    years = result["years"]
    assert sum(y["trades"] for y in years) == s["trades"]
    growth = 1.0
    for y in years:
        growth *= 1 + y["strategy"]
    assert growth - 1 == pytest.approx(s["total_return"])  # the years chain to the whole

    costs = result["costs"]
    assert [c["cost_pct"] for c in costs] == [0, 0.05, 0.1, 0.2]
    assert costs[1]["total_return"] == pytest.approx(s["total_return"])
    assert costs[0]["total_return"] >= costs[1]["total_return"] >= costs[3]["total_return"]

    variations = result["variations"]
    whats = {v["what"] for v in variations}
    assert {"sma[0] length", "sma[1] length", "sma[2] length", "max_trades"} <= whats
    assert all(v["change"] in (-0.5, -0.25, -0.1, 0.1, 0.25, 0.5) for v in variations)
    assert f"{len(variations)} variations were tried" in result["summary"]

    rows = {w["symbol"]: w for w in result["watchlist"]}
    assert set(rows) == {"SPY", "NVDA", "ZZZZ"}  # AAPL is the run itself
    assert rows["SPY"]["note"] is None
    assert rows["SPY"]["trades"] > 0
    assert rows["NVDA"]["note"] == "No cached bars for NVDA"  # never loaded: not downloaded
    assert "ZZZZ" in rows["ZZZZ"]["note"]

    assert sum(r["trades"] for r in result["regimes"]) == s["trades"]
    assert sum(r["share_of_bars"] for r in result["regimes"]) == pytest.approx(1)
    tercile = {r["tercile"]: r for r in result["volatility"]}
    assert sum(r["trades"] for r in tercile.values()) == s["trades"]
    assert sum(r["share_of_bars"] for r in tercile.values()) == pytest.approx(1)
    assert tercile["low"]["share_of_bars"] == pytest.approx(
        tercile["high"]["share_of_bars"], abs=0.01
    )

    luck = result["luck"]
    assert (luck["copies"], luck["block_days"], len(luck["copy_returns"])) == (50, 21, 50)
    assert luck["total_return"] == s["total_return"]
    assert 0 <= luck["better_than"] <= 1
    assert result["luck_note"] is None
    assert research(api, symbols=["SPY", "NVDA", "AAPL", "ZZZZ"]) == result  # reproducible


def test_without_costs_some_are_tried_and_a_failing_symbol_is_a_row(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.api.backtest as module  # noqa: PLC0415 - run_on evaluates each symbol (B5)

    real = module.evaluate

    def evaluate(body: Any, *args: Any, **kwargs: Any) -> Any:
        if body.symbol == "SPY":
            raise ValueError("an indicator could not run here")
        return real(body, *args, **kwargs)

    monkeypatch.setattr(module, "evaluate", evaluate)
    result = research(api, settings={"cost_pct": 0}, symbols=["SPY"])
    assert [c["cost_pct"] for c in result["costs"]] == [0, 0.05, 0.1, 0.2]
    assert result["watchlist"] == [
        {
            "symbol": "SPY",
            "total_return": None,
            "cagr": None,
            "buy_and_hold_cagr": None,
            "trades": None,
            "note": "an indicator could not run here",
        }
    ]


def test_a_python_strategys_parameters_are_varied(api: TestClient) -> None:
    strategy = {"kind": "python", "profile": "position", "module": "breakout_weekly_trend"}
    result = research(api, strategy=strategy)
    whats = {v["what"] for v in result["variations"]}
    assert {"breakout_weekly_trend length", "breakout_weekly_trend trend"} <= whats


def test_the_day_profile_has_no_luck_check_yet(api: TestClient) -> None:
    ma = {"indicator": 0, "output": "ma"}
    day = {
        "kind": "rules",
        "profile": "day",
        "indicators": [{"id": "sma", "params": {"length": 20}}],
        "long": {"entry": [[{"left": {"price": "close"}, "op": "crosses_above", "right": ma}]]},
    }
    result = research(api, strategy=day, interval="5m")
    assert result["luck"] is None
    assert "minute bars" in result["luck_note"]
    assert "minute bars" in result["summary"]


def test_a_research_is_saved_listed_reopened_and_deleted(api: TestClient) -> None:
    result = research(api)
    saved = {"request": {"symbol": "AAPL", "strategy": CROSS}, "result": result}
    put = api.put("/api/research/MA%20cross", json={"revision": 0, "research": saved})
    assert put.status_code == 200
    assert put.json()["revision"] == 1
    listed = api.get("/api/research").json()
    assert [(x["name"], x["symbol"], x["profile"]) for x in listed] == [
        ("MA cross", "AAPL", "position")
    ]
    back = api.get("/api/research/MA%20cross").json()["research"]
    assert back["result"] == result
    # A stored document that no longer validates (an older model) hides no other in the list.
    api.app.state.research.put("Old", 0, {"schema_version": 1, "research": {"x": 1}})  # type: ignore[attr-defined]
    names = {(x["name"], x["symbol"]) for x in api.get("/api/research").json()}
    assert names == {("Old", ""), ("MA cross", "AAPL")}
    # One saved with a replay cursor (ignored before V1a-9, refused by a run now) still opens.
    cursor = {"request": {**saved["request"], "cursor": "2020-01-02"}, "result": result}
    api.app.state.research.put("Cut", 0, {"schema_version": 1, "research": cursor})  # type: ignore[attr-defined]
    assert api.get("/api/research/Cut").json()["research"]["result"] == result
    stale = api.put("/api/research/MA%20cross", json={"revision": 0, "research": saved})
    assert stale.status_code == 409
    assert api.delete("/api/research/MA%20cross", params={"revision": 1}).status_code == 204
    missing = api.get("/api/research/MA%20cross")
    assert (missing.status_code, missing.json()["code"]) == (404, "research_not_found")


def test_claude_explains_the_numbers(api: TestClient) -> None:
    result = research(api)
    claude = Claude()
    api.app.state.claude = anthropic.Anthropic(  # type: ignore[attr-defined]
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(claude)),
    )
    claude.answer(
        {
            "id": "msg_x",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": "The result did not hold across costs."}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 2000, "output_tokens": 300},
        }
    )
    body = {"research": result, "strategy": CROSS, "model": "claude-haiku-5-5", "effort": "low"}
    r = api.post("/api/research/explain", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["text"] == "The result did not hold across costs."
    assert r.json()["usage"]["cost_usd"] == pytest.approx((2000 * 0.1 + 300 * 0.5) / 1e6)
    sent = claude.body()
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["output_config"] == {"effort": "low"}  # plain text: no schema
    assert "do not advise buying or selling" in sent["system"][0]["text"]
    facts = json.loads(sent["messages"][0]["content"])
    assert facts["strategy"] == CROSS
    assert "copy_returns" not in facts["research"]["luck"]  # the share is sent, not fifty numbers
    assert facts["research"]["summary"] == result["summary"]


def test_without_a_key_there_is_no_explanation(api: TestClient) -> None:
    api.app.state.claude = None  # type: ignore[attr-defined]
    result = research(api)
    r = api.post("/api/research/explain", json={"research": result, "strategy": CROSS})
    assert (r.status_code, r.json()["code"]) == (503, "claude_not_configured")
