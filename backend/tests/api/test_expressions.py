"""Expressions in the API (NT3, ADR 0166): the live check, the saved ones, a screen's expression
rows against the same rows built from fields and indicators, a watcher's expression row against
NT2's template on every bar, its message, and the refusals."""

from __future__ import annotations

from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis.expr_eval import Context, Values
from app.analysis.screen import expressions
from app.analysis.watch import SHOWN_TEXT, verdicts
from app.backtest.signals import IndicatorSource
from app.data.alerts import AlertService
from app.data.bar_service import BarService
from app.data.trading_calendar import calendar_for
from app.models.bars import Interval
from app.models.screens import ScreenFilters
from tests.api.test_expr_tail import USER_LINE
from tests.api.test_screens import SOURCE, run, watchlist
from tests.api.test_watchers import (
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    clock,
    service,
)

__all__ = ["clock", "service"]  # the watchers' fixtures


def check(client: TestClient, text: str, interval: str = "1D") -> dict[str, Any]:
    got = client.post("/api/expressions/check", json={"text": text, "interval": interval})
    assert got.status_code == 200, got.text
    return got.json()


def save(client: TestClient, name: str, text: str, revision: int = 0) -> Any:
    return client.put(f"/api/expressions/{name}", json={"text": text, "revision": revision})


def test_the_check_gives_the_kind_and_the_look_back_or_where_it_is_wrong(api: TestClient) -> None:
    ok = check(api, "mean(rsi(14), 50)")
    assert ok == {"ok": True, "text": "mean(rsi(14), 50)", "kind": "number", "lookback": 64,
                  "price": False, "column": None, "message": None}  # fmt: skip
    assert check(api, USER_LINE)["kind"] == "bool"
    assert check(api, "sma(20)")["price"] is True
    bad = check(api, "close > hour")
    assert (bad["ok"], bad["column"]) == (False, 9)
    assert "intraday bars only" in bad["message"]
    assert check(api, "close > hour", "5m")["ok"] is True
    assert check(api, "__import__('os')")["ok"] is False


def test_the_check_takes_the_names_a_state_machine_remembers(api: TestClient) -> None:
    def ask(text: str, *names: str) -> dict[str, Any]:
        body = {"text": text, "remembered": names}
        return api.post("/api/expressions/check", json=body).json()

    known = ask("close > @level", "entry_close", "level")
    assert (known["ok"], known["kind"]) == (True, "bool")
    assert ask("close > @stop", "level")["column"] == 9
    assert ask("close > @level")["ok"] is False


def test_a_saved_expression_is_written_out_and_a_cycle_is_refused(api: TestClient) -> None:
    made = save(api, "trend", "sma(20) > sma(50)")
    assert made.status_code == 200, made.text
    assert check(api, "$trend and rsi(14) > 50")["text"] == "sma(20) > sma(50) and rsi(14) > 50"
    assert save(api, "loop", "$loop or close > 1").status_code == 422
    assert save(api, "a", "$trend and close > 1").status_code == 200
    assert save(api, "trend", "$a", revision=1).status_code == 422  # trend -> a -> trend
    assert save(api, "bad name", "close").status_code == 422
    body = api.get("/api/expressions").json()
    assert "rising" in body["functions"]
    assert "close" in body["names"]
    assert 'days_to("holiday")' in body["names"]
    listed = body["expressions"]
    assert [e["name"] for e in listed] == ["a", "trend"]
    assert api.delete("/api/expressions/a", params={"revision": 1}).status_code == 204
    missing = check(api, "$a")
    assert not missing["ok"]
    assert "a" in missing["message"]


def test_a_text_too_long_once_its_names_are_written_out_is_refused(api: TestClient) -> None:
    # Each saved text fits, but the written-out text a rule stores would pass the 500 limit.
    long = " and ".join(["close > sma(20)"] * 17)
    assert len(long) < 500 < 2 * len(long)
    assert save(api, "half", long).status_code == 200
    got = check(api, "$half or $half")
    assert not got["ok"]
    assert "written out" in got["message"]


def _filters(groups: list[dict[str, Any]], indicators: list[dict[str, Any]]) -> dict[str, Any]:
    return {"filters": {"indicators": indicators, "groups": groups}, "source": SOURCE}


def test_a_screens_expression_rows_pass_the_symbols_their_twins_pass(api: TestClient) -> None:
    watchlist(api)
    twins = run(api, _filters(
        [{"rows": [
            {"left": {"field": "price"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}},
            {"left": {"indicator": 1, "output": "rsi"}, "op": "gt", "right": {"value": 40}},
        ]}],
        [{"id": "sma", "params": {"length": 20}}, {"id": "rsi", "params": {}}],
    ))  # fmt: skip
    mine = run(api, _filters(
        [{"rows": [
            {"left": {"expr": "close > sma(20)"}},
            {"left": {"expr": "rsi(14)"}, "op": "gt", "right": {"value": 40}},
        ]}],
        [],
    ))  # fmt: skip
    assert [r["symbol"] for r in mine["rows"]] == [r["symbol"] for r in twins["rows"]]
    assert mine["failed"] == twins["failed"]
    keys = [c["key"] for c in mine["columns"]]
    assert keys[-2:] == ["=close > sma(20)", "=rsi(14)"]
    kinds = {c["key"]: c["kind"] for c in mine["columns"]}
    assert (kinds["=close > sma(20)"], kinds["=rsi(14)"]) == ("label", "ratio")
    for a, b in zip(mine["rows"], twins["rows"], strict=True):
        assert a["values"]["=close > sma(20)"] == "true"
        assert a["values"]["=rsi(14)"] == pytest.approx(b["values"]["1:rsi"], rel=1e-12)


@pytest.mark.parametrize(
    ("row", "said"),
    [
        ({"left": {"expr": "$trend"}}, "written out"),
        ({"left": {"expr": "rsi(14)", "ago": 2}, "op": "gt", "right": {"value": 1}}, "lag"),
        ({"left": {"expr": "rsi(14)"}}, "not true or false"),
        ({"left": {"expr": "close > hour"}}, "intraday bars only"),
        ({"left": {"field": "price"}}, "true/false expression alone"),
        ({"left": {"expr": "close >"}}, "col 8"),
    ],
)
def test_a_screen_refuses_a_bad_expression_row(
    api: TestClient, row: dict[str, Any], said: str
) -> None:
    watchlist(api)
    got = api.put("/api/screens/Bad", json={**_filters([{"rows": [row]}], []), "revision": 0})
    assert got.status_code == 422
    assert said in got.text


def test_the_user_line_judges_every_bar_as_nt2s_template(e2e_client: TestClient) -> None:
    template = ScreenFilters.model_validate({
        "indicators": [{"id": "sma", "params": {"length": n}} for n in (20, 50, 200)],
        "groups": [{"rows": [
            {"left": {"indicator": 0, "output": "ma"}, "op": "gt",
             "right": {"indicator": 1, "output": "ma"}},
            {"left": {"indicator": 1, "output": "ma"}, "op": "gt",
             "right": {"indicator": 2, "output": "ma"}},
            *({"left": {"indicator": i, "output": "ma"}, "op": "gt",
               "right": {"indicator": i, "output": "ma", "ago": 5}} for i in range(3)),
        ]}],
    })  # fmt: skip
    line = ScreenFilters.model_validate({"groups": [{"rows": [{"left": {"expr": USER_LINE}}]}]})
    service_ = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    for symbol in ("AAPL", "NVDA", "TEVA.TA"):
        result = service_.get_bars(symbol, Interval.D1, limit=10**9, positive=False)
        frame = result.frame
        source = IndicatorSource(frame, Interval.D1, lambda _, f=frame: f, [], result.symbol)

        def own(i: str, p: Any, source: IndicatorSource = source) -> Any:
            return source(i, None, p)

        outputs = [source(ind.id, None, ind.params) for ind in template.indicators]
        values = Values(
            {}, expressions(line, Interval.D1), Context(frame, own, calendar_for(result.symbol))
        )
        want = verdicts(template.groups, frame, [*outputs, {}])
        got = verdicts(line.groups, frame, [values])
        assert (want == 1).sum() > 100, symbol
        np.testing.assert_array_equal(got, want, err_msg=symbol)


def test_an_expression_watcher_fires_and_names_its_values(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 300)
    rule = {"groups": [{"rows": [
        {"left": {"expr": "close > sma(20)"}},
        {"left": {"expr": "rsi(14)"}, "op": "gt", "right": {"value": 0}},
    ]}]}  # fmt: skip
    made = e2e_client.post("/api/alerts", json={
        "symbol": "AAPL", "title": "Above", "trigger": "every",
        "rule": {"kind": "watcher", "filters": rule},
    })  # fmt: skip
    assert made.status_code == 201, made.text
    assert _check(service) == []
    clock[0] = _after_close(result, n - 200)
    fired = _check(service)
    assert len(fired) == 1
    assert fired[0].title.startswith("Above: close > sma(20) true AND rsi(14) ")
    assert " > 0" in fired[0].title


def test_a_long_expression_is_cut_in_the_message_and_markup_stays_text(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 300)
    # close > sma(20) turns true in the window; the rest always holds
    text = " and ".join(["close > sma(20)", *(f"close > sma({k}) * 0.5" for k in range(2, 10))])
    assert len(text) > SHOWN_TEXT
    made = e2e_client.post("/api/alerts", json={
        "symbol": "AAPL", "title": "Long <b>&", "trigger": "every",
        "rule": {"kind": "watcher", "filters": {"groups": [{"rows": [{"left": {"expr": text}}]}]}},
    })  # fmt: skip
    assert made.status_code == 201, made.text
    _check(service)
    clock[0] = _after_close(result, n - 200)
    fired = _check(service)
    assert len(fired) == 1
    assert fired[0].title == f"Long <b>&: {text[: SHOWN_TEXT - 1]}… true"


def test_a_watcher_refuses_hour_on_daily_bars_and_a_saved_name(e2e_client: TestClient) -> None:
    for text, said in (("hour > 10", "intraday bars only"), ("$x", "written out")):
        got = e2e_client.post("/api/alerts", json={
            "symbol": "AAPL", "title": "T", "trigger": "every",
            "rule": {"kind": "watcher", "filters": {"groups": [{"rows": [
                {"left": {"expr": text}}]}]}},
        })  # fmt: skip
        assert got.status_code == 422
        assert said in got.text
