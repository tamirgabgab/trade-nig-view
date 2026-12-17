"""The tool catalogue (XY7, ADR 0178) against the app's own ``TestClient``: every tool answers,
none changes ``app.db``, every endpoint is on the read allowlist, the limits hold, the values are
the API's at full precision and ``display`` is ``app.display.fmt``'s."""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.display import fmt
from app.models.settings import AppSettings
from app.tools import catalog
from app.tools.catalog import Send
from tests.skills.conftest import SKILLS, load, openapi
from tests.skills.test_skill_runs import ok
from tests.tools.conftest import ARGS, tables

#: The POSTs that write a trial to ``app.db`` (B4, DT1): never a tool (the user's answer 4).
TRIAL_WRITERS = frozenset({"POST /backtest", "POST /setup-history", "POST /evaluate/luck"})
#: The one POST a tool sends: it computes and keeps nothing.
READ_POSTS = frozenset({"POST /indicators/compute"})


def strip(node: Any) -> Any:
    """``node`` without the catalogue's ``display`` keys."""
    if isinstance(node, dict):
        return {k: strip(v) for k, v in node.items() if k != "display"}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(node, list):
        return [strip(v) for v in node]  # pyright: ignore[reportUnknownVariableType]
    return node


def test_every_tool_has_an_example_call() -> None:
    assert set(ARGS) == set(catalog.TOOLS)


@pytest.mark.usefixtures("api")
def test_every_tool_answers_and_changes_nothing_in_app_db(app_db: Path, send: Send) -> None:
    path = app_db
    before = tables(path)
    for name in catalog.TOOLS:
        result = catalog.call(name, ARGS[name], send)
        assert "answer" in result, name
        json.loads(catalog.render(result))  # JSON text, under the cap
        assert tables(path) == before, f"{name} changed app.db"
    for helper in sorted(catalog.HELPERS):  # the reads behind display
        assert send("GET", helper.split(" ", 1)[1], None)[0] == 200
        assert tables(path) == before, helper


def test_the_seeds_are_read(api: TestClient, send: Send) -> None:
    """An empty store would pass the app.db check trivially."""
    alerts = catalog.call("alerts", {}, send)["answer"]["alerts"]
    assert len(alerts) == 2
    assert len(catalog.call("journal", {}, send)["answer"]["entries"]) == 1
    assert len(catalog.call("backtest_runs", {}, send)["answer"]) == 1
    accounts = catalog.call("paper_accounts", {}, send)["answer"]
    assert accounts[0]["display"]["capital"] == fmt(100_000, "money", currency="₪", rate=3.326)


def test_every_endpoint_is_a_read_on_the_allowlist() -> None:
    paths = openapi()["paths"]
    for template in catalog.ALLOWED:
        method, route = template.split(" ", 1)
        assert method.lower() in paths["/api" + route], template
        assert method == "GET" or template in READ_POSTS, template
    assert {t.endpoint for t in catalog.TOOLS.values()} | catalog.HELPERS == catalog.ALLOWED


def test_no_tool_endpoint_is_a_skills_write_or_a_trial() -> None:
    writes: set[str] = set()
    for name in SKILLS:
        writes |= set(load(name).WRITES)
    assert writes  # the alerts' and the journal's
    assert not catalog.ALLOWED & (writes | TRIAL_WRITERS)


def test_the_values_are_the_apis_and_display_is_fmt(api: TestClient, send: Send) -> None:
    """With Settings > Numbers far from the defaults, every number's display is ``fmt``'s with
    the symbol's tick, and the answer without ``display`` is the API's, unchanged."""
    document = ok(api.get("/api/settings"))
    settings = document["settings"]
    settings["numbers"] = {
        **settings["numbers"],
        "rounding": "floor",
        "negative": "parens",
        "plus": False,
        "grouping": "space",
        "compact": "off",
        "digits": {**settings["numbers"]["digits"], "percent": 1, "ratio": 0},
    }
    ok(api.put("/api/settings", json={"revision": document["revision"], "settings": settings}))
    ticks = {s["symbol"]: s["decimals"] for s in ok(api.get("/api/symbols"))}
    quotes = catalog.call("quotes", ARGS["quotes"], send)["answer"]
    assert strip(quotes) == [
        {k: v for k, v in q.items() if k != "spark"}
        for q in ok(api.get("/api/quotes", params={"symbols": "AAPL,MSFT"}))
    ]
    negative = 0
    for q in quotes:
        d = ticks[q["symbol"]]
        assert q["display"]["last"] == fmt(q["last"], "price", decimals=d)
        assert q["display"]["change"] == fmt(q["change"], "price", signed=True, decimals=d)
        assert q["display"]["change_pct"] == fmt(q["change_pct"], "percent", signed=True)
        negative += q["change"] < 0
    assert negative  # the parens are seen
    assert any(q["display"]["change"].startswith("(") for q in quotes)
    bars = catalog.call("bars", {"symbol": "AAPL", "limit": 3}, send)["answer"]
    assert strip(bars) == ok(
        api.get("/api/bars", params={"symbol": "AAPL", "interval": "1D", "limit": 3})
    )
    for bar in bars["bars"]:
        assert bar["display"]["close"] == fmt(bar["close"], "price", decimals=ticks["AAPL"])
        assert bar["display"]["volume"] == fmt(bar["volume"], "volume")
    run = catalog.call("backtest_runs", {}, send)["answer"][0]["summary"]
    assert run["display"]["total_return"] == fmt(run["total_return"], "fraction", signed=True)


def test_an_indicator_keeps_its_last_rows_of_every_output_and_writes_an_overlay_as_a_price(
    api: TestClient, send: Send
) -> None:
    full = ok(api.post("/api/indicators/compute", json={"symbol": "AAPL", "id": "bb"}))
    result = catalog.call("indicator", {"symbol": "AAPL", "id": "bb", "limit": 4}, send)
    got = result["answer"]
    assert got["time"] == full["time"][-4:]
    outputs = {k: v for k, v in got["outputs"].items() if k != "display"}
    assert outputs == {k: v[-4:] for k, v in full["outputs"].items()}
    shown = got["outputs"]["display"]
    assert shown == {k: [fmt(x, "price", decimals=2) for x in v] for k, v in outputs.items()}
    n = len(full["time"])
    assert result["cut"] == [
        f"time: 4 of {n} kept (the last)",
        f"outputs.*: 4 of {n} kept (the last)",
    ]
    rsi = catalog.call("indicator", {"symbol": "AAPL", "id": "rsi", "limit": 1}, send)["answer"]
    assert rsi["outputs"]["display"]["rsi"] == [fmt(rsi["outputs"]["rsi"][0], "number")]


def test_a_saved_run_without_its_curves_and_with_its_first_trades(
    api: TestClient, send: Send
) -> None:
    saved = ok(api.get("/api/backtest/runs/1"))
    result = catalog.call("backtest_run", {"run_id": 1, "limit": 2}, send)
    got = result["answer"]["response"]
    for curve in ("time", "equity", "buy_and_hold_equity", "days", "rolling"):
        assert curve not in got
    assert strip(got["trades"]) == saved["response"]["trades"][:2]
    assert strip(got["strategy"]) == saved["response"]["strategy"]
    n = len(saved["response"]["trades"])
    assert result["cut"] == [f"response.trades: 2 of {n} kept (the first)"]
    assert len(catalog.render(result)) < len(json.dumps(saved)) / 10


def test_limits_are_kept_and_capped(api: TestClient, send: Send) -> None:
    assert len(catalog.call("alerts", {"limit": 1}, send)["answer"]["alerts"]) == 1
    assert len(catalog.call("bars", {"symbol": "AAPL", "limit": 7}, send)["answer"]["bars"]) == 7
    for name, too_many in (("bars", 501), ("indicator", 501), ("journal", 201), ("news", 51)):
        args = {**ARGS[name], "limit": too_many}
        with pytest.raises(catalog.InputError, match="less than or equal"):
            catalog.call(name, args, send)
    with pytest.raises(catalog.InputError, match="Extra inputs"):
        catalog.call("watchlists", {"name": "x"}, send)
    with pytest.raises(catalog.InputError, match="No tool 'orders'"):
        catalog.call("orders", {}, send)


def test_an_answer_over_the_cap_is_cut_with_a_note(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(catalog, "MAX_CHARS", 50)
    result = {"answer": "x" * 200}
    text = catalog.render(result)
    full = json.dumps(result, separators=(",", ":"))
    assert text.startswith(full[:50] + "\n[cut: ")
    assert text.endswith(
        f"the answer is {len(full)} characters, over 50; ask with a smaller limit]"
    )


def test_a_refusal_is_its_title_and_detail(send: Send) -> None:
    with pytest.raises(catalog.ProblemError, match=r"^ChartLab refused it: .+") as refused:
        catalog.call("bars", {"symbol": "NOPE"}, send)
    assert "NOPE" in str(refused.value)


def test_the_screeners_fields_once_computed(api: TestClient, send: Send) -> None:
    for symbol in ("AAPL", "MSFT"):
        api.get(f"/api/bars?symbol={symbol}&interval=1D")
    deadline = time.monotonic() + 60
    rows = catalog.call("screen_fields", ARGS["screen_fields"], send)["answer"]
    while any(r["pending"] for r in rows):
        assert time.monotonic() < deadline
        time.sleep(0.05)
        rows = catalog.call("screen_fields", ARGS["screen_fields"], send)["answer"]
    for row in rows:
        v = row["values"]
        d = v["display"]  # beside the numbers, in their own dict
        assert d["change_pct"] == fmt(v["change_pct"], "percent", signed=True)
        assert d["atr_pct"] == fmt(v["atr_pct"], "percent", signed=True)
        assert d["price"] == fmt(v["price"], "price", decimals=2)


def test_a_symbols_list_goes_comma_separated_and_a_fields_list_repeated() -> None:
    tool = catalog.TOOLS["screen_fields"]
    args = tool.params.model_validate({"symbols": ["AAPL", "^GSPC"], "fields": ["price", "sector"]})
    assert catalog.request(tool, args) == (
        "GET",
        "/screens/values?symbols=AAPL%2C%5EGSPC&fields=price&fields=sector",
        None,
    )
    run = catalog.TOOLS["backtest_run"]
    assert catalog.request(run, run.params.model_validate({"run_id": 7})) == (
        "GET",
        "/backtest/runs/7",
        None,
    )


def _send_of(answers: Mapping[str, Any]) -> Send:
    def send(method: str, url: str, body: Mapping[str, Any] | None) -> tuple[int, Any]:
        return 200, answers[url.split("?", maxsplit=1)[0]]

    return send


def test_display_never_overwrites_a_key_of_the_answer() -> None:
    send = _send_of(
        {
            "/quotes": [{"symbol": "X", "last": 1.0, "display": "X"}],
            "/settings": {"settings": AppSettings().model_dump(mode="json")},
            "/symbols": [],
        }
    )
    with pytest.raises(AssertionError, match="'display' is already a key"):
        catalog.call("quotes", {"symbols": ["X"]}, send)
