"""``/api/screens`` (LP9): the fields against hand values on the fixtures' rows, the run as a job
(progress, Stop with a partial result, the stored result), saved screens and the refusals."""

from __future__ import annotations

import csv
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import screens as screens_module
from app.api.jobs import Jobs
from app.models.bars import IntArray, Interval
from app.models.symbols import SymbolInfo
from tests.conftest import Budget

DAILY = Path(__file__).resolve().parents[3] / "frontend" / "e2e" / "data" / "daily"
SYMBOLS = ["AAPL", "MSFT", "^GSPC", "BTC-USD", "TEVA.TA", "TA35.TA"]


def rows_of(symbol: str) -> dict[str, np.ndarray]:
    """The fixture's columns, adjusted as the bars are (each price times adj_close / close)."""
    path = DAILY / f"{symbol.replace('^', '_')}.csv"
    with path.open() as f:
        rows = list(csv.DictReader(f))
    col = {k: np.array([float(r[k]) for r in rows]) for k in ("open", "high", "low", "close")}
    factor = np.array([float(r["adj_close"]) for r in rows]) / col["close"]
    out = {k: v * factor for k, v in col.items()}
    out["volume"] = np.array([float(r["volume"]) for r in rows])
    return out


def watchlist(client: TestClient, symbols: list[str] = SYMBOLS, name: str = "LP9") -> None:
    saved = client.put(
        f"/api/watchlists/{name}",
        json={"revision": 0, "sections": [{"title": "All", "symbols": symbols}]},
    )
    assert saved.status_code == 200, saved.text


def run(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    started = client.post("/api/screens/run", json=body)
    assert started.status_code == 200, started.text
    job = started.json()
    deadline = time.monotonic() + 60
    while job["state"] == "running":
        assert time.monotonic() < deadline
        time.sleep(0.05)
        job = client.get(f"/api/planner/jobs/{job['id']}").json()
    got = client.get(f"/api/screens/jobs/{job['id']}")
    assert got.status_code == 200, got.text
    return got.json()


def gt(field: str, value: float) -> dict[str, Any]:
    return {"left": {"field": field}, "op": "gt", "right": {"value": value}}


SOURCE = {"watchlist": "LP9"}


def body(
    groups: list[dict[str, Any]], indicators: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    return {"filters": {"indicators": indicators or [], "groups": groups}, "source": SOURCE}


def test_the_fields_against_the_fixtures_rows(api: TestClient) -> None:
    watchlist(api)
    fields = [f["id"] for f in api.get("/api/screens/fields").json()["fields"]]
    groups = [
        {
            "op": "or",  # every field is read, and every symbol with a price passes
            "rows": [
                gt("price", 0),
                *[gt(f, -1e12) for f in fields if f not in ("regime", "sector")],
            ],
        }
    ]
    result = run(api, body(groups))
    assert result["partial"] is False
    assert result["total"] == len(SYMBOLS)
    hit = {r["symbol"]: r for r in result["rows"]}
    aapl = hit["AAPL"]["values"]
    a = rows_of("AAPL")
    c, o, v = a["close"], a["open"], a["volume"]
    assert hit["AAPL"]["time"] == "2026-11-20"
    assert aapl["price"] == pytest.approx(c[-1], rel=1e-12)
    assert aapl["change_pct"] == pytest.approx(100 * (c[-1] / c[-2] - 1), rel=1e-9)
    assert aapl["gap_pct"] == pytest.approx(100 * (o[-1] / c[-2] - 1), rel=1e-9)
    assert aapl["volume"] == v[-1]
    assert aapl["volume_ratio"] == pytest.approx(v[-1] / v[-21:-1].mean(), rel=1e-9)
    high, low = a["high"][-252:].max(), a["low"][-252:].min()
    assert aapl["from_high_52w_pct"] == pytest.approx(100 * (c[-1] / high - 1), rel=1e-9)
    assert aapl["from_low_52w_pct"] == pytest.approx(100 * (c[-1] / low - 1), rel=1e-9)
    assert 0 <= aapl["volatility_percentile"] <= 100
    assert aapl["age_days"] > 0
    assert [c["key"] for c in result["columns"]][:3] == ["price", "age_days", "change_pct"]
    # The index has no volume: an OR with a price row still passes it, its volume empty.
    assert hit["^GSPC"]["values"]["volume"] is None


def test_a_hits_line_is_its_last_20_closed_closes(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FL1 (ADR 0245): of the run's own bars, so never the one still forming (ADR 0161)."""
    watchlist(api, ["AAPL"])
    closes = rows_of("AAPL")["close"].tolist()
    (hit,) = run(api, body([]))["rows"]
    assert (hit["time"], hit["spark"]) == ("2026-11-20", pytest.approx(closes[-20:], rel=1e-12))
    # 11:00 in New York on the last bar's day.
    monkeypatch.setattr(screens_module, "now", lambda: datetime(2026, 11, 20, 16, tzinfo=UTC))
    (hit,) = run(api, body([]))["rows"]
    assert (hit["time"], hit["spark"]) == ("2026-11-19", pytest.approx(closes[-21:-1], rel=1e-12))


def test_the_percentile_and_regime_are_b5s(api: TestClient) -> None:
    """The same values as /watchlist/screen's on the same bar (one implementation)."""
    watchlist(api, ["AAPL", "MSFT"])
    regime = {"left": {"field": "regime"}, "op": "in", "right": {"values": [-1, 0, 1]}}
    columns = run(api, body([{"rows": [gt("volatility_percentile", -1), regime]}]))
    examples = api.get("/api/strategies").json()["examples"]
    b5 = api.post(
        "/api/watchlist/screen",
        json={"symbols": ["AAPL", "MSFT"], "strategy": examples[0]["strategy"], "interval": "1D"},
    ).json()["rows"]
    for row, theirs in zip(columns["rows"], b5, strict=True):
        assert row["values"]["volatility_percentile"] == theirs["volatility_percentile"]
        assert row["values"]["regime"] == theirs["regime"]


def test_a_longer_interval_is_the_calculators_last_value(api: TestClient) -> None:
    watchlist(api, ["AAPL"])
    ema = {"id": "ema", "params": {"length": 10}, "interval": "1W"}
    groups = [
        {
            "rows": [
                {"left": {"field": "price"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}},
                gt("price", 1e9),
            ],
            "op": "or",
        }
    ]
    result = run(api, body(groups, [ema]))
    value = result["rows"][0]["values"]["0:ma"] if result["rows"] else None
    computed = api.post(
        "/api/indicators/compute",
        json={
            "symbol": "AAPL",
            "interval": "1D",
            "id": "ema",
            "params": {"length": 10},
            "indicator_interval": "1W",
            "start": 1_760_000_000,
        },
    ).json()
    assert result["columns"][-1]["label"] == "EMA 10 (1W)"
    last = computed["outputs"]["ma"][computed["time"].index("2026-11-20")]
    if value is None:  # the close is below its weekly EMA: read it from a row that shows it
        value = run(
            api,
            body(
                [
                    {
                        "rows": [
                            {
                                "left": {"indicator": 0, "output": "ma"},
                                "op": "gt",
                                "right": {"value": 0},
                            }
                        ]
                    }
                ],
                [ema],
            ),
        )["rows"][0]["values"]["0:ma"]
    assert value == pytest.approx(last, rel=1e-12)


def test_left_out_and_why(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    watchlist(api, ["AAPL", "^GSPC", "BTC-USD"])
    sma = {"id": "sma", "params": {"length": 1000}}
    groups = [
        {"rows": [gt("volume_ratio", 0)]},
        {"rows": [{"left": {"indicator": 0, "output": "ma"}, "op": "gt", "right": {"value": 0}}]},
    ]
    result = run(api, body(groups, [sma]))
    why = {x["symbol"]: x["reason"] for x in result["left_out"]}
    assert why["^GSPC"] == "no volume"
    assert why["BTC-USD"].startswith("too young: SMA 1000 needs 1,000 daily bars, it has 800")
    assert [r["symbol"] for r in result["rows"]] == ["AAPL"]
    # A last bar behind the others on its calendar is stale.
    real = screens_module.last_closed

    def behind(t: IntArray, iv: Interval, info: SymbolInfo, now: datetime) -> int:
        return real(t, iv, info, now) - (info.symbol == "AAPL")

    monkeypatch.setattr(
        screens_module,
        "last_closed",
        behind,
    )
    watchlist(api, ["AAPL", "MSFT"], name="LP9b")
    stale = run(api, {"filters": {"groups": []}, "source": {"watchlist": "LP9b"}})
    assert stale["left_out"] == [
        {"symbol": "AAPL", "reason": "stale: its last bar is 19/11/2026, others' 20/11/2026"}
    ]
    assert [r["symbol"] for r in stale["rows"]] == ["MSFT"]


def test_a_gate_with_until_and_a_row_with_no_state_yet(api: TestClient) -> None:
    """LK7: the groups screen as their text does, and a Schmitt row that never left its band says
    so (its value is there: it is not "too young")."""
    watchlist(api, ["AAPL", "MSFT", "^GSPC"])
    low = {**gt("price", 0), "op": "lt", "right": {"value": 1e8}, "until": 1e9}
    gate = {"op": "at_least", "k": 2, "rows": [low, gt("price", 1000), gt("price", 1)]}
    words = "at_least(2, schmitt(close, 100000000, 1000000000), close > 1000, close > 1)"
    asked = [body([gate]), body([{"rows": [{"left": {"expr": words}}]}])]
    form, text = ([r["symbol"] for r in run(api, b)["rows"]] for b in asked)
    assert form == text == ["AAPL", "MSFT", "^GSPC"]
    never = {**low, "right": {"value": 0.001}}
    (why,) = {x["reason"] for x in run(api, body([{"rows": [never]}]))["left_out"]}
    assert why == (
        "Price has no state yet: it is between 0.00 and 1,000,000,000.00, and was not outside "
        "them within the last 100 bars"
    )


def test_a_failed_row_is_counted_not_left_out(api: TestClient) -> None:
    watchlist(api, ["AAPL", "MSFT"])
    result = run(api, body([{"rows": [gt("price", 1e9)]}]))
    assert result["rows"] == []
    assert result["left_out"] == []
    assert result["failed"] == 2


def test_stop_returns_what_it_reached(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    watchlist(api, SYMBOLS)
    real = screens_module._screen_one  # pyright: ignore[reportPrivateUsage]
    jobs = cast("Jobs", cast("FastAPI", api.app).state.planner_jobs)

    def slow(symbol: str, *args: Any) -> Any:
        if symbol == "^GSPC":  # the third: stop the run while it screens it
            jobs.last[screens_module.JOB_KIND].stop.set()
        return real(symbol, *args)

    monkeypatch.setattr(screens_module, "_screen_one", slow)
    result = run(api, {**body([]), "name": None})
    assert result["partial"] is True
    assert [r["symbol"] for r in result["rows"]] == ["AAPL", "MSFT", "^GSPC"]
    assert result["total"] == len(SYMBOLS)


def test_saved_screens(budget: Budget, api: TestClient) -> None:
    watchlist(api, ["AAPL", "MSFT"])
    screen = body([{"rows": [gt("price", 0)]}])
    made = api.put("/api/screens/Cheap", json={**screen, "revision": 0})
    assert made.status_code == 200, made.text
    assert made.json()["result"] is None
    assert api.put("/api/screens/Cheap", json={**screen, "revision": 0}).status_code == 409
    result = run(api, {**screen, "name": "Cheap"})
    started = time.perf_counter()
    listed = api.get("/api/screens").json()["screens"]
    budget(time.perf_counter() - started, 0.2)  # from the store
    assert listed[0]["result"] == result
    renamed = api.post("/api/screens/Cheap/rename", json={"name": "Dear", "revision": 1})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["result"] == result  # the result goes with it
    # Other filters on the same name: the stored result is no longer theirs.
    other = body([{"rows": [gt("price", 1)]}])
    changed = api.put("/api/screens/Dear", json={**other, "revision": 2})
    assert changed.json()["result"] is None
    imported = api.post(
        "/api/screens/import",
        json={"screens": [{"name": "Dear", **screen}, {"name": "New", **other}]},
    )
    assert [s["name"] for s in imported.json()["screens"]] == ["Dear", "New"]
    assert imported.json()["screens"][0]["result"] == result  # the same filters again
    assert api.delete("/api/screens/Dear", params={"revision": 1}).status_code == 409
    assert api.delete("/api/screens/Dear", params={"revision": 4}).status_code == 204
    assert [s["name"] for s in api.get("/api/screens").json()["screens"]] == ["New"]
    assert api.delete("/api/screens/Gone", params={"revision": 1}).status_code == 404


def test_a_result_stored_before_the_line_still_lists(api: TestClient) -> None:
    """FL1 (ADR 0245) added `spark` to a row: one stored before it has none until run again."""
    watchlist(api, ["AAPL", "MSFT"])
    screen = body([])
    api.put("/api/screens/S", json={**screen, "revision": 0})
    result = run(api, {**screen, "name": "S"})
    store = cast("FastAPI", api.app).state.screen_results
    stored = store.get("S")[1]
    for row, listed in zip(stored["result"]["rows"], result["rows"], strict=True):
        del row["spark"]
        listed["spark"] = []
    store.put_all({"S": stored})
    assert api.get("/api/screens").json()["screens"][0]["result"] == result


def test_a_stopped_run_is_not_stored(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    watchlist(api, ["AAPL", "MSFT"])
    screen = body([])
    api.put("/api/screens/S", json={**screen, "revision": 0})
    jobs = cast("Jobs", cast("FastAPI", api.app).state.planner_jobs)
    real = screens_module._screen_one  # pyright: ignore[reportPrivateUsage]

    def stop(symbol: str, *args: Any) -> Any:
        jobs.last[screens_module.JOB_KIND].stop.set()
        return real(symbol, *args)

    monkeypatch.setattr(screens_module, "_screen_one", stop)
    assert run(api, {**screen, "name": "S"})["partial"] is True
    assert api.get("/api/screens").json()["screens"][0]["result"] is None


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"indicators": [{"id": "vwap"}]}, "intraday bars only"),
        ({"indicators": [{"id": "pivots"}]}, "no value on the last bar"),
        ({"indicators": [{"id": "ema", "interval": "4h"}]}, "longer than the chart's"),
        ({"indicators": [{"id": "ema", "params": {"length": 0}}]}, ""),
        (
            {
                "indicators": [{"id": "ema"}],
                "groups": [
                    {
                        "rows": [
                            {
                                "left": {"indicator": 0, "output": "nope"},
                                "op": "gt",
                                "right": {"value": 1},
                            }
                        ]
                    }
                ],
            },
            "no output",
        ),
        (
            {
                "groups": [
                    {
                        "rows": [
                            {
                                "left": {"field": "age_days"},
                                "op": "lt",
                                "right": {"value": 2},
                                "until": 6,
                            }
                        ]
                    }
                ]
            },
            "counted to now",
        ),
    ],
)
def test_refusals(api: TestClient, change: dict[str, Any], says: str) -> None:
    watchlist(api, ["AAPL"])
    filters: dict[str, Any] = {"indicators": [], "groups": [], **change}
    got = api.post("/api/screens/run", json={"filters": filters, "source": SOURCE})
    assert got.status_code == 422, got.text
    assert says in got.text


def test_the_research_universe_and_a_missing_watchlist_are_refused(api: TestClient) -> None:
    filters: dict[str, Any] = {"groups": []}
    research = api.post(
        "/api/screens/run", json={"filters": filters, "source": {"universe": "research"}}
    )
    assert research.status_code == 422
    missing = api.post(
        "/api/screens/run", json={"filters": filters, "source": {"watchlist": "Gone"}}
    )
    assert missing.status_code == 404


def test_the_trading_universe(api: TestClient) -> None:
    app = cast("FastAPI", api.app)
    result = run(api, {"filters": {"groups": []}, "source": {"universe": "trading"}})
    assert result["total"] == len(app.state.universe.symbols)
    assert len(result["rows"]) + len(result["left_out"]) == result["total"]


def test_a_saved_screens_result_is_kept_by_what_is_not_its_own(api: TestClient) -> None:
    """The review's findings: a rename to the same name, a run of an edited draft under the
    screen's name, a delete undone: none of them loses the stored result."""
    watchlist(api, ["AAPL", "MSFT"])
    screen = body([{"rows": [gt("price", 0)]}])
    api.put("/api/screens/S", json={**screen, "revision": 0})
    result = run(api, {**screen, "name": "S"})
    same = api.post("/api/screens/S/rename", json={"name": "S", "revision": 1})
    assert same.json()["result"] == result
    run(api, {**body([{"rows": [gt("price", 1)]}]), "name": "S"})  # edited, not saved
    assert api.get("/api/screens").json()["screens"][0]["result"] == result
    revision = api.get("/api/screens").json()["screens"][0]["revision"]
    assert api.delete("/api/screens/S", params={"revision": revision}).status_code == 204
    back = api.post("/api/screens/import", json={"screens": [{"name": "S", **screen}]})
    assert back.json()["screens"][0]["result"] == result
    assert result["rows"][0]["decimals"] == 2


def test_an_import_is_checked_as_a_save(api: TestClient) -> None:
    bad = {"filters": {"indicators": [{"id": "pivots"}], "groups": []}, "source": SOURCE}
    got = api.post("/api/screens/import", json={"screens": [{"name": "Bad", **bad}]})
    assert got.status_code == 422
    assert api.get("/api/screens").json()["screens"] == []


def test_the_sectors_are_a_fixed_list(api: TestClient) -> None:
    sectors = api.get("/api/screens/fields").json()["sectors"]
    assert sectors[0] == "Information Technology"
    assert sectors[-2:] == ["Tel Aviv 35", "No sector"]
    watchlist(api, ["AAPL", "SPY"])
    tech = {"left": {"field": "sector"}, "op": "in", "right": {"values": [0]}}
    result = run(api, body([{"rows": [tech]}]))
    assert [r["symbol"] for r in result["rows"]] == ["AAPL"]
    assert result["rows"][0]["values"]["sector"] == "Information Technology"
