"""NT5's event studies through the app (ADR 0168) on the end-to-end data, offline: a run as a job,
its notes, the cache by hash, the saved studies, Watch this and its refusals; the instants an
event was known; the signals read no bar after their own."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis import event_research as er
from app.api.event_research import EventResearch, SetRead, known_at, signals_of, variants_of
from app.backtest.market import close_times, session_hours
from app.backtest.measured import TableSpread
from app.backtest.signals import IndicatorSource
from app.data.bar_service import AFTER_HOURS_S, PRE_MARKET_S, BarService
from app.data.calendar_events import CalendarEvent
from app.data.research import ResearchUniverse, Stay
from app.data.spread_profile import SpreadCurve
from app.data.trading_calendar import nyse_hours
from app.errors import ChartLabError
from app.models.bars import BarFrame, Interval
from app.models.event_research import EventStudyRequest
from app.models.settings import AppSettings

RSI_LOW = {
    "indicators": [{"id": "rsi", "params": {"length": 14}}],
    "groups": [
        {
            "rows": [
                {
                    "left": {"indicator": 0, "output": "rsi"},
                    "op": "lt",
                    "right": {"value": 30},
                }
            ]
        }
    ],
}


def _run(client: TestClient, status: int = 200, /, **body: Any) -> dict[str, Any]:
    started = client.post("/api/research/events", json=body)
    assert started.status_code == 202, started.text
    job = started.json()["id"]
    deadline = time.monotonic() + 120
    while client.get(f"/api/planner/jobs/{job}").json()["state"] == "running":
        assert time.monotonic() < deadline
        time.sleep(0.1)
    got = client.get(f"/api/research/events/jobs/{job}")
    assert got.status_code == status, got.text
    return got.json()


def test_a_study_of_mondays_on_two_symbols_and_a_missing_one(e2e_client: TestClient) -> None:
    body = {
        "title": "Mondays",
        "set": {"kind": "symbols", "symbols": ["AAPL", "MSFT", "NOPE"]},
        "window": {"weekdays": [1]},
        "horizons": [1, 5],
        "regime": False,
    }
    r = _run(e2e_client, **body)
    assert (r["set_size"], r["studied"], r["horizons"]) == (3, 2, [1, 5])
    assert [x["symbol"] for x in r["left_out"]] == ["NOPE"]
    assert "watchlist" in r["watch_why"]  # several symbols: no watcher scope
    assert "survivorship" in r["survivorship"]
    (v,) = r["variants"]
    assert [h["horizon"] for h in v["horizons"]] == [1, 5]
    assert {s["symbol"] for s in v["symbols"]} == {"AAPL", "MSFT"}
    # Each occurrence is a Monday (the bar the window becomes true on, its date's weekday).
    days = {datetime.fromtimestamp(o["time"], UTC).date().isoweekday() for o in r["occurrences"]}
    assert days == {1}
    h1 = v["horizons"][0]
    assert h1["n"] > 0
    assert h1["too_few"] is False
    assert r["family"] == 2 * 3  # (the set + 2 symbols) x 2 horizons
    assert r["tried"] >= 2  # this condition's two horizons among the set's trials
    again = _run(e2e_client, **body)
    assert again["id"] == r["id"]  # the same inputs: the kept result


def test_a_sweep_gives_a_variant_a_value(e2e_client: TestClient) -> None:
    r = _run(
        e2e_client,
        set={"kind": "symbols", "symbols": ["AAPL"]},
        filters=RSI_LOW,
        sweep={"group": 0, "row": 0, "values": [30, 40]},
        horizons=[5],
        regime=False,
    )
    assert [v["value"] for v in r["variants"]] == [30, 40]
    n30, n40 = (v["horizons"][0]["n"] for v in r["variants"])
    assert n40 >= n30  # a looser threshold crosses at least as often


def test_saved_studies(e2e_client: TestClient) -> None:
    r = _run(e2e_client, set={"kind": "symbols", "symbols": ["AAPL"]}, filters=RSI_LOW)
    put = e2e_client.put("/api/research/events/saved/Oversold", json={"id": r["id"]})
    assert put.status_code == 200, put.text
    listed = e2e_client.get("/api/research/events/saved").json()
    assert [(s["name"], s["id"]) for s in listed] == [("Oversold", r["id"])]
    assert e2e_client.get("/api/research/events/saved/Oversold").json()["id"] == r["id"]
    assert e2e_client.delete("/api/research/events/saved/Oversold").status_code == 204
    assert e2e_client.get("/api/research/events/saved/Oversold").status_code == 404
    missing = e2e_client.put("/api/research/events/saved/X", json={"id": "nope"})
    assert missing.status_code == 404


def test_watch_this_makes_a_watcher_that_trades_as_the_study(e2e_client: TestClient) -> None:
    r = _run(
        e2e_client,
        title="RSI under 30",
        set={"kind": "symbols", "symbols": ["AAPL"]},
        filters=RSI_LOW,
        horizons=[1, 10],
        regime=False,
    )
    assert r["watch_why"] is None
    h = next(x for x in r["variants"][0]["horizons"] if x["horizon"] == 10)
    made = e2e_client.post(
        "/api/research/events/watch", json={"id": r["id"], "variant": 0, "horizon": 10}
    )
    if h["too_few"]:
        assert made.status_code == 422
        return
    assert made.status_code == 201, made.text
    alert = made.json()
    try:
        assert alert["rule"]["kind"] == "watcher"
        assert alert["trigger"] == "every"  # each edge: the study's occurrences
        assert alert["follow_up"]["horizon"] == 10
        assert alert["research"]["low"] == h["mean_ci"]["low"]
        assert alert["research"]["n"] == h["n"]
    finally:
        e2e_client.delete(f"/api/alerts/{alert['id']}")


def test_an_around_window_is_studied_but_not_watched(e2e_client: TestClient) -> None:
    r = _run(
        e2e_client,
        set={"kind": "symbols", "symbols": ["AAPL", "JPM"]},
        around={"kind": "dividend", "start": 0, "end": 2},
        horizons=[1],
        regime=False,
    )
    assert r["studied"] == 1  # JPM has no dividend held
    assert [x["symbol"] for x in r["left_out"]] == ["JPM"]
    assert "event" in r["watch_why"]
    made = e2e_client.post("/api/research/events/watch", json={"id": r["id"], "horizon": 1})
    assert made.status_code == 422


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ({"filters": {}}, "ask something"),
        ({"window": {"hours": [10]}}, "time of day"),
        ({"interval": "1h", "set": {"kind": "research"}, "window": {"weekdays": [1]}}, "daily"),
        (
            {
                "filters": {
                    "groups": [
                        {
                            "rows": [
                                {"left": {"field": "age_days"}, "op": "lt", "right": {"value": 2}}
                            ]
                        }
                    ]
                }
            },
            "Age",
        ),
        ({"window": {"weekdays": [1]}, "horizons": [5, 5]}, "repeat"),
        ({"around": {"kind": "earnings", "start": -2, "end": 0}}, "known only once"),
    ],
)
def test_the_studies_refused(e2e_client: TestClient, body: dict[str, Any], why: str) -> None:
    got = e2e_client.post(
        "/api/research/events", json={"set": {"kind": "symbols", "symbols": ["AAPL"]}, **body}
    )
    assert got.status_code == 422
    assert why in got.text


def test_the_research_universe_waits_for_load_then_reads_its_members(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = {"set": {"kind": "research"}, "window": {"weekdays": [1]}, "horizons": [1]}
    refused = _run(e2e_client, 422, **body, regime=False)
    assert "Load the research universe" in refused["detail"]
    app = cast(FastAPI, e2e_client.app)
    service = cast(BarService, app.state.bar_service)
    assert e2e_client.post("/api/research-universe/load").status_code == 204

    today = int(datetime.now(UTC).timestamp()) // 86_400 * 86_400

    def cached(info: Any, base: Any, tail: Any = None) -> Any:
        try:
            got = service.daily(info)  # the members' bars as the cache would hold them
        except ChartLabError:
            return None  # GONE: none held
        if info.symbol == "NVDA":  # a new member: today's bar only, not closed yet
            one = got.frame.take(slice(len(got.frame) - 1, None))
            return replace(got, frame=replace(one, time=np.array([today], dtype=np.int64)))
        return got

    studies = cast(EventResearch, app.state.event_research)
    held = studies._research  # pyright: ignore[reportPrivateUsage]
    assert held is not None
    left = date(2019, 6, 28)  # AAPL as if it had left the index then
    members = [
        replace(m, stays=(Stay(m.stays[0].first, left),)) if m.info.symbol == "AAPL" else m
        for m in held.members
    ]
    monkeypatch.setattr(service, "cached", cached)
    monkeypatch.setattr(studies, "_research", ResearchUniverse(members, held.etfs, held.as_of))
    r = _run(e2e_client, **body, regime=False)
    assert r["set_size"] == len(members)
    left_out = {x["symbol"]: x["reason"] for x in r["left_out"]}
    assert left_out == {"GONE": "no daily bars yet", "NVDA": "no closed bars yet"}
    assert "50.00% of the past members" in r["survivorship"]  # GONE of GONE and AAPL
    aapl = [o for o in r["occurrences"] if o["symbol"] == "AAPL"]
    assert aapl  # point in time: its occurrences while it was in the index only
    assert max(datetime.fromtimestamp(o["time"], UTC).date() for o in aapl) <= left
    assert any(o["symbol"] == "MSFT" and o["time"] > aapl[-1]["time"] for o in r["occurrences"])

    # The membership refreshed (AAPL never left): the cache does not answer with the old one.
    monkeypatch.setattr(studies, "_research", held)
    again = _run(e2e_client, **body, regime=False)
    assert again["id"] != r["id"]
    assert max(o["time"] for o in again["occurrences"] if o["symbol"] == "AAPL") > aapl[0]["time"]


def test_a_research_member_is_read_as_the_same_symbol_by_name(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Adjusted for dividends, the benchmark too, as in every other set and as the watcher Watch
    this makes reads them: the same occurrences, at the same entries and returns."""
    service = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    assert e2e_client.post("/api/research-universe/load").status_code == 204

    def cached(info: Any, *_: Any) -> Any:
        return None if info.symbol == "GONE" else service.daily(info)

    monkeypatch.setattr(service, "cached", cached)
    against = {"benchmark": "SPY", "show": "slope", "slope_length": 20}
    beating = {"left": {"indicator": 0, "output": "slope"}, "op": "gt", "right": {"value": 0}}
    body = {
        "filters": {
            "indicators": [{"id": "rel_strength", "params": against}],
            "groups": [{"rows": [beating]}],
        },
        "horizons": [1, 21],
        "regime": False,
    }
    members = ["AAPL", "JPM", "MSFT", "NVDA"]  # in the index since before SPY's first bar here
    named = _run(e2e_client, **body, set={"kind": "symbols", "symbols": members})
    research = _run(e2e_client, **body, set={"kind": "research"})
    assert {o["symbol"] for o in research["occurrences"]} == set(members)
    assert research["occurrences"] == named["occurrences"]


# --- The instants and the signals ---------------------------------------------------------------


def _info(e2e_client: TestClient, symbol: str = "AAPL") -> Any:
    return cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service).resolve(symbol)


def test_when_an_event_was_known(e2e_client: TestClient) -> None:
    info = _info(e2e_client)
    hours = session_hours(info)
    assert hours is not None
    days, opens, closes = hours

    def at(d: date) -> tuple[int, int]:
        i = int(np.searchsorted(days, d.toordinal() - date(1970, 1, 1).toordinal()))
        return int(opens[i]), int(closes[i])

    thu, fri, mon = date(2026, 7, 30), date(2026, 7, 31), date(2026, 8, 3)
    earn = CalendarEvent(thu, "earnings", "yahoo", "AAPL", "Earnings")
    assert known_at(earn, hours) == at(thu)[1]  # unknown time: at the close
    before = CalendarEvent(thu, "earnings", "yahoo", "AAPL", "E", when="before_open")
    assert known_at(before, hours) == at(thu)[0]
    saturday = CalendarEvent(date(2026, 8, 1), "earnings", "yahoo", "AAPL", "E", when="after_close")
    assert known_at(saturday, hours) == at(mon)[0]  # the next session's open
    assert known_at(CalendarEvent(fri, "dividend", "alpaca", "AAPL", "D"), hours) == at(fri)[0]
    holiday = CalendarEvent(date(2026, 9, 7), "holiday", "nyse", None, "Labor Day")
    assert known_at(holiday, hours) == at(date(2026, 9, 8))[0]  # the next session's open
    boi = CalendarEvent(thu, "boi_rate", "boi", None, "BoI", time="16:00")
    assert known_at(boi, hours) == int(datetime(2026, 7, 30, 13, 0, tzinfo=UTC).timestamp())


def test_the_extended_hours_are_entered_in_them_at_the_assumed_spread(
    e2e_client: TestClient,
) -> None:
    """30m bars of a whole session and of a half one, 04:00 to four hours after the close: each
    may be entered after but the session's last (without ``extended``: those whose next bar is in
    the regular hours, 15 minutes before the close). A measured spread is the regular hours'."""
    days, opens, closes = nyse_hours()
    at = [int(np.searchsorted(days, date(2026, 11, d).toordinal() - 719_163)) for d in (25, 27)]
    ends = [(int(opens[k]) - PRE_MARKET_S, int(closes[k]) + AFTER_HOURS_S) for k in at]
    parts = [np.arange(a, b, 1800, dtype=np.int64) for a, b in ends]
    assert [len(p) for p in parts] == [32, 26]
    time_ = np.concatenate(parts)
    one = np.ones(len(time_))
    frame = BarFrame(time_, one, one, one, one, one, one, session=np.repeat(days[at], [32, 26]))
    info = _info(e2e_client)
    whole = SetRead(info, frame, None, extended=True).enterable(Interval.MIN30)
    assert np.flatnonzero(~whole).tolist() == [31, 57]
    regular = SetRead(info, frame, None).enterable(Interval.MIN30)
    assert np.flatnonzero(regular).tolist() == [*range(10, 23), *range(42, 49)]

    s = AppSettings()
    flat = SpreadCurve(
        "quoted", np.array([0.0, 23_400.0]), np.array([20.0, 20.0]), np.array([2026]),
        np.array([1.0]), sessions=20, as_of=int(days[at[0]]),
    )  # fmt: skip
    spread = TableSpread(cast(Any, None), "quoted", fixed={"AAPL": flat})
    costs = EventResearch.costs_of(info, frame, Interval.MIN30, s, spread)
    assumed = s.notifications.follow_up.spread_us_pct / 100
    assert costs.half_open is not None
    assert costs.half_close is not None
    inside = (time_ >= np.repeat(opens[at], [32, 26])) & (time_ < np.repeat(closes[at], [32, 26]))
    # The first bar after the close opens on the close's own instant, the session's last.
    first_after = np.concatenate(([False], inside[:-1])) & ~inside
    assert costs.half_open.tolist() == np.where(inside | first_after, 0.001, assumed).tolist()
    last_before = np.concatenate((inside[1:], [False])) & ~inside
    assert costs.half_close.tolist() == np.where(inside | last_before, 0.001, assumed).tolist()


@pytest.mark.parametrize("interval", [Interval.D1, Interval.H1])
def test_the_signals_read_no_later_bar(e2e_client: TestClient, interval: Interval) -> None:
    """Prefix property: the signals on the first k bars are the full series' first k, a weekly
    indicator (LP8) and an event window among them."""
    service = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    got = service.get_bars("AAPL", interval, limit=10**9, seconds=True, positive=False)
    frame, info = got.frame.take(slice(-600, None)), got.symbol
    weekly = (
        {"id": "sma", "params": {"length": 5}, "interval": "1W"}
        if interval == Interval.D1
        else None
    )
    indicators = [{"id": "rsi", "params": {"length": 14}}, *([weekly] if weekly else [])]
    rows = [{"left": {"indicator": 0, "output": "rsi"}, "op": "lt", "right": {"value": 45}}]
    if weekly:
        rows.append(
            {"left": {"field": "price"}, "op": "gt", "right": {"indicator": 1, "output": "ma"}}
        )
    req = EventStudyRequest.model_validate(
        {
            "set": {"kind": "symbols", "symbols": ["AAPL"]},
            "interval": interval.value,
            "filters": {"indicators": indicators, "groups": [{"op": "or", "rows": rows}]},
            "window": {"weekdays": [1, 2, 3]},
        }
    )
    variants = [f for _, f in variants_of(req)]
    closes = close_times(frame.time, interval, info)
    n = len(frame)
    known = closes[[n // 10, n // 3, 2 * n // 3]] - 1
    now = datetime.now(UTC).timestamp()

    def context(longer: Interval) -> Any:
        own = service.get_bars("AAPL", longer, limit=10**9, positive=False)
        return own.frame.take(close_times(own.frame.time, longer, info) <= now)

    def run(k: int) -> tuple[er.Bools, ...]:
        f = frame.take(slice(0, k))
        seen = known[known < closes[k - 1]]
        longer = [Interval.W1] if weekly else []
        source = IndicatorSource(f, interval, context, longer, info, None)
        around = er.around_mask(closes[:k], seen, 0, 30)
        return signals_of(f, interval, info, variants, source, 0, around)

    full = run(n)
    assert full[0].any()
    for k in (n // 5, n // 3 + 1, n // 2, 2 * n // 3 + 2, n - 7):
        assert run(k)[0].tolist() == full[0][:k].tolist()


def test_a_weekly_indicator_is_read_on_daily_bars(e2e_client: TestClient) -> None:
    weekly = {
        "indicators": [{"id": "sma", "params": {"length": 5}, "interval": "1W"}],
        "groups": [
            {
                "rows": [
                    {
                        "left": {"field": "price"},
                        "op": "crosses_above",
                        "right": {"indicator": 0, "output": "ma"},
                    }
                ]
            }
        ],
    }
    r = _run(e2e_client, set={"kind": "symbols", "symbols": ["AAPL"]}, filters=weekly)
    assert r["studied"] == 1
    assert r["occurrences_total"] > 0
