"""``/api/machine`` (LK15, ADR 0243) on the e2e universe: a machine's state on the last closed bar
is the Watch board's, bar after bar; a window and a replay move nothing; its lane and marks are the
same run; a draft is read as the watcher it becomes; what followed its states is the Event study's
answer on their entries, on one symbol or all of the watcher's; and what has no states says why."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis import machine_history
from app.analysis.expr_eval import Context
from app.analysis.machine import MERGED, Machine, Track
from app.api import lanes as lanes_api
from app.api.event_research import EventResearch
from app.data.alerts import AlertService
from app.data.bar_service import BarService, BarsResult, CachedBars
from app.data.research import ResearchUniverse, Stay
from app.models.bars import Interval
from tests.api.test_board_api import _rows  # pyright: ignore[reportPrivateUsage]
from tests.api.test_lanes import at, lanes, occurrences, research, watcher
from tests.api.test_machine_watchers import (
    ALWAYS,
    MACHINE,
    REVERSAL,
    _body,  # pyright: ignore[reportPrivateUsage]
    _watch,  # pyright: ignore[reportPrivateUsage]
    _whole,  # pyright: ignore[reportPrivateUsage]
)
from tests.api.test_watchers import (
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    clock,
    service,
)
from tests.api.test_watchers import _watch as _rows_watch  # pyright: ignore[reportPrivateUsage]

__all__ = ["at", "clock", "service"]  # the watchers' fixtures, and the lanes' clock

pytestmark = pytest.mark.usefixtures("at")


def read(client: TestClient, of: dict[str, Any], **more: Any) -> dict[str, Any]:
    got = client.post("/api/machine", json={"symbol": "AAPL", "of": of, **more})
    assert got.status_code == 200, got.text
    return got.json()


def draft(machine: dict[str, Any] = MACHINE, **rule: Any) -> dict[str, Any]:
    return {"kind": "draft", "rule": _body(machine, **rule)["rule"]}


def bar(result: BarsResult, k: int, interval: str = "1D") -> dict[str, Any]:
    return {"time": int(result.frame.time[k]), "interval": interval}


def stands(got: dict[str, Any], names: list[str]) -> dict[str, Any]:
    """The window's last bar as the page says it: its state, how long, what it remembers."""
    code = got["states"][-1]
    if code == "-":
        return {"state": None}
    if code == "0":
        return {"state": "Idle"}
    step = got["steps"][-1]
    assert step["state"] == int(code)
    return {
        "state": names[int(code)],
        "bars": len(got["time"]) - 1 - step["at"],
        "remembered": step["remembered"],
    }


@pytest.mark.parametrize("machine", [MACHINE, REVERSAL], ids=["breakout", "reversal"])
def test_the_last_closed_bar_is_the_watch_boards(
    e2e_client: TestClient, service: AlertService, clock: list[float], machine: dict[str, Any]
) -> None:
    result = _daily(e2e_client)
    names = ["Idle", *(s["name"] for s in machine["states"])]
    clock[0] = _after_close(result, 3000)
    of = watcher(_watch(e2e_client, machine))
    seen: set[str | None] = set()
    for k in range(3000, 3060, 3):
        clock[0] = _after_close(result, k)
        _check(service)
        (row,) = _rows(e2e_client)
        board = row["machine"]
        got = read(e2e_client, of)
        assert got["time"] == [
            datetime.fromtimestamp(int(result.frame.time[k]), UTC).date().isoformat()
        ]
        mine = stands(got, names)
        assert mine == {x: board[x] for x in mine}
        counted = got["coverage"]
        assert (counted["bars"], counted["last"]) == (k + 1, got["time"][0])
        assert [s["here"] for s in counted["states"]] == [int(n == board["state"]) for n in names]
        seen.add(board["state"])
    assert seen >= ({*names} if machine is MACHINE else {*names} - {"Idle"})


def test_a_window_is_cut_from_the_whole_history(e2e_client: TestClient, clock: list[float]) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 4000)
    _, track = _whole(result)
    breakouts = np.flatnonzero(track.states[:-1] + track.states[1:] == 2) + 1
    first = int(breakouts[breakouts > 2500][0])  # in Breakout already on its first bar
    of = draft()
    got = read(e2e_client, of, start=int(result.frame.time[first]), to=bar(result, 3500))
    assert len(got["time"]) == 3500 - first + 1
    assert got["states"] == "".join(str(s) for s in track.states[first:3501])
    want = [s for s in track.steps if s.at <= 3500]
    begins = next(k for k, s in enumerate(want) if s.at >= first) - 1
    assert [(s["at"], s["state"], s["cause"]) for s in got["steps"]] == [
        (s.at - first, s.state, s.cause) for s in want[begins:]
    ]
    assert got["steps"][0]["at"] <= 0
    for mine, step in zip(got["steps"], want[begins:], strict=True):
        assert {r["name"]: r["value"] for r in mine["remembered"]} == pytest.approx(step.kept)
        assert all(r["price"] for r in mine["remembered"])
    # a bar alone says what the window says of it, and the counts are the whole history's in both
    alone = read(e2e_client, of, to=bar(result, 3400))
    assert (alone["states"], len(alone["time"])) == (got["states"][3400 - first], 1)
    assert alone["coverage"] == got["coverage"]
    assert got["coverage"]["bars"] == 4001


def test_a_replay_counts_what_had_closed_by_its_bar(
    e2e_client: TestClient, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 2500)
    then = read(e2e_client, draft())
    clock[0] = _after_close(result, 4000)
    k = bar(result, 2500)
    replayed = read(e2e_client, draft(), to=k, replay=k)
    assert replayed == then
    # an hourly chart's bar inside day 2501 knows day 2500
    hour = {"time": int(result.frame.time[2501]) + 15 * 3600, "interval": "1h"}
    assert read(e2e_client, draft(), to=hour, replay=hour) == then


def test_the_bar_still_forming_has_no_state(
    e2e_client: TestClient, clock: list[float], monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _daily(e2e_client)
    k = len(result.frame) - 1
    clock[0] = _after_close(result, k)
    of = watcher(_watch(e2e_client))
    monkeypatch.setattr(lanes_api, "now", lambda: _after_close(result, k) - 5 * 3600)  # still open
    got = read(e2e_client, of, to=bar(result, k))
    assert (got["time"], got["coverage"]["bars"]) == ([got["coverage"]["last"]], k)
    drawn = lanes(e2e_client, of)
    assert len(drawn["time"]) == drawn["closed"] == len(drawn["lanes"][0]["states"]) == k


def test_its_lane_is_the_same_run_and_every_ringing_entry_is_marked(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    m, track = _whole(result)
    rung = next(s for s in track.steps if s.at > 3000 and m.states[s.state].name == "Continuation")
    clock[0] = _after_close(result, rung.at - 1)
    of = watcher(_watch(e2e_client))
    _check(service)
    clock[0] = _after_close(result, rung.at)
    assert len(_check(service)) == 1
    got = lanes(e2e_client, of)
    (lane,) = got["lanes"]
    assert lane["machine"] == {"names": ["Idle", "Breakout", "Pullback", "Continuation"],
                               "again": []}  # fmt: skip
    assert (lane["label"], lane["folds"], got["more"]) == ("State", False, 0)
    drawn = read(e2e_client, of, start=0)
    assert drawn["time"] == got["time"][-2000:]  # a window's most
    assert drawn["states"] == lane["states"][-2000:]
    known = len(lane["states"]) - len(lane["states"].lstrip("-"))  # where the bars settle it
    rings = [s for s in track.steps if known < s.at <= rung.at and m.states[s.state].ring]
    assert [x["at"] for x in got["marks"]] == [s.at for s in rings]
    assert len(rings) == sum(drawn["coverage"]["states"][k]["entries"] for k in (1, 3))
    assert [x["kind"] for x in got["marks"]] == ["would"] * (len(rings) - 1) + ["fired"]
    assert got["marks"][-1]["text"] == "Fired on entering Continuation"
    assert got["marks"][0]["text"] == "Would have fired on entering Breakout: not in the log"
    assert occurrences(e2e_client, of) == {
        "time": [got["time"][s.at] for s in rings], "bars": rung.at + 1, "extended": False,
    }  # fmt: skip
    # a window of it moves nothing
    a = rung.at - 100
    part = lanes(e2e_client, of, start=int(result.frame.time[a]))
    assert part["lanes"][0]["states"] == lane["states"][a:]
    assert part["marks"] == [{**x, "at": x["at"] - a} for x in got["marks"] if x["at"] >= a]


def test_a_state_that_goes_to_itself_is_entered_again(
    e2e_client: TestClient, clock: list[float]
) -> None:
    """A restart is a row that leads to its own state: a new stay, on the lane too."""
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 3000)
    start = {"when": "close > lag(highest(high, 5), 1)", "to": "Breakout"}
    machine = {
        "start": [start],
        "states": [{"name": "Breakout", "limit": 10, "ring": True, "moves": [start]}],
    }
    of = watcher(_watch(e2e_client, machine))
    counted = read(e2e_client, of)["coverage"]["states"][1]
    got = lanes(e2e_client, of)
    again = got["lanes"][0]["machine"]["again"]
    assert counted["moves"] == [len(again)]
    assert len(again) > 100
    assert len(got["marks"]) == counted["entries"] > len(again)
    states = got["lanes"][0]["states"]
    assert {states[k - 1 : k + 1] for k in again} == {"11"}


def test_a_machine_that_is_never_known(e2e_client: TestClient, clock: list[float]) -> None:
    clock[0] = _after_close(_daily(e2e_client), 300)
    got = read(e2e_client, draft(ALWAYS))
    assert (got["states"], got["steps"]) == ("-", [])
    assert got["coverage"]["unknown"] == got["coverage"]["bars"] == 301
    assert {s["entries"] for s in got["coverage"]["states"]} == {0}
    assert {s["stay"] for s in got["coverage"]["states"]} == {None}


def test_a_state_it_is_found_in_is_an_entry_that_no_row_counts(
    e2e_client: TestClient, clock: list[float]
) -> None:
    clock[0] = _after_close(_daily(e2e_client), 1500)
    got = read(e2e_client, draft(REVERSAL), start=0)
    assert got["steps"][0]["cause"] == MERGED
    states = got["coverage"]["states"]
    exits = sum(sum(s["moves"]) + s["cancelled"] + s["timed_out"] for s in states)
    assert sum(s["entries"] for s in states) == exits + 1


def test_the_same_bars_are_run_once(
    e2e_client: TestClient, clock: list[float], monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 6000)
    runs: list[int] = []
    engine = machine_history.run

    def counted(m: Machine, ctx: Context) -> Track:
        runs.append(len(ctx.frame))
        return engine(m, ctx)

    monkeypatch.setattr(machine_history, "run", counted)
    machine_history._runs.clear()  # pyright: ignore[reportPrivateUsage]
    of = watcher(_watch(e2e_client))
    first = read(e2e_client, of)
    assert read(e2e_client, draft()) == first
    lanes(e2e_client, of)
    k = bar(result, 1500)
    read(e2e_client, of, to=k, replay=k)
    assert runs == [6001]
    clock[0] = _after_close(result, 6001)  # a new bar
    read(e2e_client, of)
    read(e2e_client, of, symbol="MSFT")
    assert runs[1] == 6002
    assert len(runs) == 3
    for k in range(6):
        read(e2e_client, draft({**MACHINE, "cancel": f"close < {k}"}))
    assert len(machine_history._runs) == machine_history.KEPT  # pyright: ignore[reportPrivateUsage]


def test_the_newest_bars_are_read(
    e2e_client: TestClient, clock: list[float], monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 2000)
    monkeypatch.setattr(machine_history, "MAX_BARS", 500)
    got = read(e2e_client, draft(), start=0)
    assert len(got["time"]) == got["coverage"]["bars"] == 500
    assert got["coverage"]["first"] == got["time"][0]


def test_a_draft_reads_the_bars_it_names(e2e_client: TestClient, clock: list[float]) -> None:
    clock[0] = 4e9
    got = read(e2e_client, draft(interval="1h", adjusted=False))
    assert (got["interval"], got["adjusted"], got["extended"]) == ("1h", False, False)
    assert isinstance(got["time"][0], int)
    real = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    assert got["coverage"]["bars"] == len(real.get_bars("AAPL", Interval.H1).frame)


def test_a_research_watchers_member_is_read_on_its_own_bars(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    own = _daily(e2e_client, "MSFT")
    clock[0] = _after_close(own, len(own.frame) - 1)
    research(service, own)
    of = draft(scope={"universe": "research"})
    assert read(e2e_client, of, symbol="ZTS") == read(e2e_client, draft(), symbol="MSFT")


def test_what_has_no_states_says_why(e2e_client: TestClient, service: AlertService) -> None:
    def refused(of: dict[str, Any], **more: Any) -> tuple[int, str]:
        got = e2e_client.post("/api/machine", json={"symbol": "AAPL", "of": of, **more})
        return got.status_code, got.json()["detail"]

    rows = _rows_watch(e2e_client)
    assert refused(watcher(rows)) == (422, "Only a state machine has states")
    assert refused({"kind": "draft", "rule": rows["rule"]})[0] == 422
    assert refused({"kind": "watcher", "alert_id": "gone"}) == (404, "This watcher was deleted")
    wrong = draft({**MACHINE, "cancel": "close <"})
    assert (
        "col 8: Cancel: "
        in e2e_client.post("/api/machine", json={"symbol": "AAPL", "of": wrong}).text
    )
    assert refused(draft(), symbol="NOPE")[0] == 404


# --- What followed ------------------------------------------------------------------------------


def followed(
    client: TestClient, of: dict[str, Any], status: int = 200, **more: Any
) -> dict[str, Any]:
    started = client.post("/api/machine/followed", json={"symbol": "AAPL", "of": of, **more})
    assert started.status_code == 202, started.text
    job = started.json()["id"]
    deadline = time.monotonic() + 120
    while client.get(f"/api/planner/jobs/{job}").json()["state"] == "running":
        assert time.monotonic() < deadline
        time.sleep(0.05)
    got = client.get(f"/api/machine/followed/jobs/{job}")
    assert got.status_code == status, got.text
    return got.json()


def test_what_followed_is_the_entries_of_each_state(
    e2e_client: TestClient, clock: list[float]
) -> None:
    """In at the next open, out at the close h bars on, the entries at least h bars apart; the
    other side is every bar whose state is known."""
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 1)
    got = followed(e2e_client, draft())
    assert got["coverage"] == read(e2e_client, draft())["coverage"]
    assert (got["set_size"], got["studied"], got["left_out"]) == (1, 1, [])
    m, track = _whole(result)
    states = [None if c == "-" else int(c) for c in _codes(e2e_client)]
    known = next(k for k, s in enumerate(states) if s is not None)
    opens, closes, n = result.frame.open, result.frame.close, len(states)
    assert [s["name"] for s in got["states"]] == ["Breakout", "Pullback", "Continuation"]
    for number, state in enumerate(got["states"], 1):
        entries = [s.at for s in track.steps if s.state == number and s.at > known]
        assert len(entries) == got["coverage"]["states"][number]["entries"]
        for stats in state["horizons"]:
            h, kept = stats["horizon"], list[int]()
            for t in entries:
                if t + h < n and (not kept or t - kept[-1] >= h):
                    kept.append(t)
            assert (stats["n"], stats["too_few"]) == (len(kept), len(kept) < got["minimum"])
            assert stats["mean_gross"] == pytest.approx(
                sum(closes[t + h] / opens[t + 1] - 1 for t in kept) / len(kept)
            )
            assert stats["baseline_n"] == n - known - h
            assert stats["mean_net"] < stats["mean_gross"]  # the costs
    assert [h["horizon"] for h in got["states"][0]["horizons"]] == [1, 5, 10, 21]
    assert m.states[3].ring


def _codes(client: TestClient) -> str:
    """Every bar's state of ``MACHINE``, as its lane has it."""
    return lanes(client, watcher(_watch(client)))["lanes"][0]["states"]


def test_a_short_is_the_other_side_and_both_are_trials_once(
    e2e_client: TestClient, clock: list[float]
) -> None:
    clock[0] = _after_close(_daily(e2e_client), 6000)
    long = followed(e2e_client, draft())
    short = followed(e2e_client, draft(), side="short")
    a, b = (x["states"][0]["horizons"][1] for x in (long, short))
    assert (a["n"], a["mean_gross"]) == (b["n"], pytest.approx(-b["mean_gross"]))
    assert short["tried"] - long["tried"] == 3 * 4  # its states and horizons, on the same set
    assert followed(e2e_client, draft())["tried"] == short["tried"]  # the same again is not new
    # a study of this symbol is counted with them
    other = followed(e2e_client, draft({**MACHINE, "cancel": "close < @level * 0.9"}))
    assert other["tried"] == short["tried"] + 3 * 4


def test_every_symbol_of_the_watchers_is_counted_together(
    e2e_client: TestClient, clock: list[float]
) -> None:
    clock[0] = _after_close(_daily(e2e_client), 5500)
    names = ["AAPL", "MSFT", "NVDA", "BTC-USD"]  # the last has no bars yet
    listed = {"revision": 0, "sections": [{"title": "S", "symbols": names}]}
    made = e2e_client.put("/api/watchlists/Three", json=listed)
    assert made.status_code == 200, made.text
    of = draft(scope={"watchlist": "Three"})
    got = followed(e2e_client, of, every=True)
    each = [read(e2e_client, of, symbol=x)["coverage"] for x in names[:3]]
    whole = got["coverage"]
    assert (got["set_size"], got["studied"]) == (4, 3)
    assert [x["symbol"] for x in got["left_out"]] == ["BTC-USD"]
    assert whole["bars"] == sum(c["bars"] for c in each)
    assert whole["unknown"] == sum(c["unknown"] for c in each)
    assert (whole["first"], whole["last"]) == (
        min(c["first"] for c in each), max(c["last"] for c in each),
    )  # fmt: skip
    for k, state in enumerate(whole["states"]):
        parts = [c["states"][k] for c in each]
        for x in ("bars", "entries", "cancelled", "timed_out", "here"):
            assert state[x] == sum(p[x] for p in parts), x
        assert state["moves"] == [sum(z) for z in zip(*(p["moves"] for p in parts), strict=True)]
        assert state["longest"] == max(p["longest"] for p in parts)
    # the chart's symbol alone, by the same watcher
    assert followed(e2e_client, of)["coverage"] == each[0]


def test_in_a_replay_nothing_after_its_bar_is_told(
    e2e_client: TestClient, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 5000)
    then = followed(e2e_client, draft())
    clock[0] = _after_close(result, 6400)
    replayed = followed(e2e_client, draft(), replay=bar(result, 5000))
    assert replayed == then
    assert replayed["coverage"]["bars"] == 5001


def test_a_member_of_the_research_universe_counts_while_it_was_one(
    e2e_client: TestClient, service: AlertService, clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    own = _daily(e2e_client, "MSFT")
    clock[0] = _after_close(own, len(own.frame) - 1)
    research(service, own)
    of = draft(scope={"universe": "research"})
    assert "Load the research universe" in followed(e2e_client, of, 422, every=True)["detail"]
    app = cast(FastAPI, e2e_client.app)
    studies = cast(EventResearch, app.state.event_research)
    assert e2e_client.post("/api/research-universe/load").status_code == 204
    held = studies._research  # pyright: ignore[reportPrivateUsage]
    assert held is not None
    first, last = date(2020, 1, 2), date(2021, 6, 30)
    info = own.symbol.model_copy(update={"symbol": "ZTS"})
    member = replace(held.members[0], info=info, stays=(Stay(first, last),))
    monkeypatch.setattr(studies, "_research", ResearchUniverse([member], held.etfs, held.as_of))
    bars = cast(BarService, app.state.bar_service)
    held_bars = bars.daily(own.symbol)

    def cached(*_: object) -> CachedBars:
        return held_bars

    monkeypatch.setattr(bars, "cached", cached)
    got = followed(e2e_client, of, every=True)
    counted = got["coverage"]
    assert (got["set_size"], got["studied"]) == (1, 1)
    assert (counted["first"], counted["last"]) == ("2020-01-02", "2021-06-30")
    assert {s["here"] for s in counted["states"]} == {0}  # it is no member now
    whole = read(e2e_client, of, symbol="ZTS")["coverage"]["states"]
    for a, b in zip(counted["states"], whole, strict=True):
        assert 0 < a["entries"] < b["entries"]


def test_what_followed_says_why_it_has_no_answer(
    e2e_client: TestClient, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 300)
    few = followed(e2e_client, draft())["states"][0]["horizons"][-1]
    assert (few["n"] > 0, few["too_few"]) == (True, True)
    assert (few["mean_net"], few["edge"], few["q"]) == (None, None, None)
    never = followed(e2e_client, draft(ALWAYS))
    assert {h["n"] for s in never["states"] for h in s["horizons"]} == {0}
    rows = _rows_watch(e2e_client)
    assert followed(e2e_client, watcher(rows), 422)["detail"] == "Only a state machine has states"
    assert "NOPE" in followed(e2e_client, draft(), 422, symbol="NOPE")["detail"]
