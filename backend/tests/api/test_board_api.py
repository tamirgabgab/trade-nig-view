"""NT6's live board: the rows a watcher's check writes (its state, N of M and the distance read
off the check's arrays), the table that serves them after a restart, the event stream's order
and its reconnects, and a row's pause and mute."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator, Generator, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.board import events, resume_from
from app.data.alerts import AlertIn, AlertService, Fired
from app.data.board import BoardService, BoardStore, TelegramState, WatchRow, key_of
from app.data.live import Tick
from app.errors import ChartLabError
from app.models.bars import BarFrame, Interval
from app.models.symbols import SymbolInfo
from tests.api.test_watchers import (
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    _watch,  # pyright: ignore[reportPrivateUsage]
    clock,
    service,
)

__all__ = ["clock", "service"]  # the watchers' fixtures


def _board(client: TestClient) -> BoardService:
    return cast(BoardService, cast(FastAPI, client.app).state.board)


def _rows(client: TestClient) -> list[dict[str, Any]]:
    got = client.get("/api/board")
    assert got.status_code == 200, got.text
    return got.json()["rows"]


# ------------------------------------------------------------------------- from the check


def test_a_check_writes_each_symbols_row_off_its_own_arrays(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    i = len(result.frame) - 50
    clock[0] = _after_close(result, i)
    made = _watch(e2e_client, "rearm")
    assert _rows(e2e_client) == []
    _check(service)
    (row,) = _rows(e2e_client)
    close = result.frame.close[: i + 1]
    sma = float(np.mean(close[-20:]))
    price = float(close[-1])
    assert row["key"] == key_of(made["id"], "AAPL")
    assert row["state"] == ("met" if price > sma else "not_met")
    assert (row["met"], row["total"]) == (1 if price > sma else 0, 1)
    (cond,) = row["conditions"]
    assert cond["label"] == "Price > SMA 20"
    assert cond["kind"] == "price"
    assert cond["left"] == pytest.approx(price)
    assert cond["right"] == pytest.approx(sma, rel=1e-9)
    assert cond["pct"] == pytest.approx(100 * (sma - price) / sma, rel=1e-9)
    assert cond["atr"] is not None  # both sides are prices: ATR 14 read from the registry
    means = np.array([float(np.mean(close[k - 20 : k])) for k in range(i - 59, i + 2)])
    gaps = means - close[i - 60 :]  # the last 61, so 60 changes
    move = float(np.sqrt(np.mean(np.diff(gaps) ** 2)))
    assert cond["gap"] == pytest.approx(sma - price, rel=1e-9)
    assert cond["sigma"] == pytest.approx((sma - price) / move, rel=1e-9)
    assert row["bar"] == int(result.frame.time[i])
    assert row["close"] == pytest.approx(price)
    assert row["next_check"] == pytest.approx(_after_close(result, i + 1) - 3600)
    assert row["checked_at"] == clock[0]
    assert (row["needed"], row["deciding"]) == ((0, None) if price > sma else (1, 0))


def test_the_first_load_after_a_restart_comes_from_the_table(
    e2e_client: TestClient, service: AlertService, clock: list[float], tmp_path: Path
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    _watch(e2e_client)
    _check(service)
    before = _rows(e2e_client)
    store = BoardStore(_store_path(e2e_client))
    try:
        again = BoardService(store, None, resolve=lambda _: None, telegram=_ok, price_s=lambda: 2.0)
        assert [r.model_dump(mode="json") for r in again.snapshot().rows] == before
    finally:
        store.close()


def _store_path(client: TestClient) -> Path:
    board = _board(client)
    return Path(board._store._conn.execute("PRAGMA database_list").fetchone()[2])  # pyright: ignore[reportPrivateUsage]


def test_no_new_bar_writes_nothing_and_a_missing_row_is_filled_without_firing(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    made = _watch(e2e_client)
    _check(service)
    board = _board(e2e_client)
    seq = board.snapshot().seq
    clock[0] += 300
    assert _check(service) == []
    assert board.snapshot().seq == seq  # no new bar: no change
    board.drop(made["id"])  # as after an upgrade: a state, no row
    clock[0] += 600  # the next check, the same last bar
    assert _check(service) == []  # filled, never fired
    (row,) = _rows(e2e_client)
    assert row["conditions"]


def test_a_paused_row_is_not_checked_and_resumes_without_firing(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 300)
    made = _watch(e2e_client)
    _check(service)
    url = f"/api/board/{made['id']}/AAPL"
    paused = e2e_client.put(url, json={"paused": True})
    assert paused.status_code == 200, paused.text
    assert paused.json()["paused_symbols"] == ["AAPL"]
    clock[0] = _after_close(result, n - 100)  # edges on the way
    assert _check(service) == []
    (row,) = _rows(e2e_client)
    assert (row["state"], row["paused"]) == ("paused", True)
    resumed = e2e_client.put(url, json={"paused": False})
    assert "paused_symbols" not in resumed.json()  # left out while empty
    (row,) = _rows(e2e_client)
    assert (row["state"], row["paused"]) == ("no_data", False)
    assert row["reason"] == "Resumed: takes its state at the next check"
    clock[0] += 600
    assert _check(service) == []  # what happened while paused is history
    (row,) = _rows(e2e_client)
    assert row["paused"] is False
    assert row["state"] in ("met", "not_met")


def test_a_watcher_made_again_keeps_its_paused_and_muted_symbols(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    """A copy of a watcher, and a deleted one put back (LK16)."""
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 300)
    made = _watch(e2e_client)
    url = f"/api/board/{made['id']}/AAPL"
    _check(service)
    e2e_client.put(url, json={"paused": True, "muted": True})
    old = service.snapshot().alerts[0]
    again = AlertIn.model_validate(old.model_dump(include=set(AlertIn.model_fields)))
    e2e_client.delete(f"/api/alerts/{made['id']}")
    copy = e2e_client.post("/api/alerts", json=again.model_dump(mode="json"))
    assert copy.status_code == 201, copy.text
    _check(service)
    (row,) = _rows(e2e_client)
    assert (row["paused"], row["muted"]) == (True, True)


def test_a_muted_row_skips_telegram_only(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    made = _watch(e2e_client)
    _check(service)
    muted = e2e_client.put(f"/api/board/{made['id']}/AAPL", json={"muted": True})
    assert muted.json()["muted_symbols"] == ["AAPL"]
    assert _rows(e2e_client)[0]["muted"] is True
    app = cast(FastAPI, e2e_client.app)
    notifier = app.state.notifier
    added: list[Any] = []

    def add(rows: list[Any], *_a: object, **_k: object) -> None:
        added.append(rows)

    notifier._outbox.add = add
    alert = service.snapshot().alerts[0]
    fired = Fired(seq=1, alert_id=alert.id, symbol="AAPL", title="t", time=0.0, kind="watcher")
    other = fired.model_copy(update={"seq": 2, "symbol": "MSFT"})
    notifier.enqueue([(fired, alert), (other, alert)])
    keys = [k for rows in added for k, *_ in rows]
    assert "alert:1" not in keys  # muted
    assert keys in ([], ["alert:2"])  # the other rings (when Telegram is configured)


def test_a_muted_row_reaches_the_follow_ups_as_muted(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """NT8: the follow-ups' check-ins and exits skip Telegram for a muted row too."""
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    made = _watch(e2e_client)
    _check(service)
    e2e_client.put(f"/api/board/{made['id']}/AAPL", json={"muted": True})
    follow = cast(FastAPI, e2e_client.app).state.follow_ups
    seen: list[set[tuple[str, str]]] = []
    real = follow.step

    def step(now: float, deadline: float, bars: bool, muted: Any = ()) -> bool:
        seen.append(set(muted))
        return real(now, deadline, bars, muted)

    monkeypatch.setattr(follow, "step", step)
    clock[0] += 600
    _check(service)
    assert seen
    assert all((made["id"], "AAPL") in m for m in seen)


def test_a_watcher_paused_or_deleted_takes_its_rows_with_it(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    made = _watch(e2e_client)
    _check(service)
    assert _rows(e2e_client)
    e2e_client.put(f"/api/alerts/{made['id']}", json={"active": False})
    assert _rows(e2e_client) == []
    e2e_client.put(f"/api/alerts/{made['id']}", json={"active": True})
    clock[0] += 600
    _check(service)
    assert _rows(e2e_client)
    e2e_client.delete(f"/api/alerts/{made['id']}")
    assert _rows(e2e_client) == []


def test_only_a_watchers_symbols_are_paused_one_by_one(
    e2e_client: TestClient, service: AlertService
) -> None:
    made = e2e_client.post(
        "/api/alerts",
        json={"symbol": "AAPL", "title": "p", "rule": {"kind": "price", "level": 1}},
    )
    got = e2e_client.put(f"/api/board/{made.json()['id']}/AAPL", json={"muted": True})
    assert got.status_code == 422


def test_a_new_watcher_is_checked_on_the_next_wake_not_the_next_watchers_turn(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    _check(service)  # the watchers' turn taken: the next is a minute away
    _watch(e2e_client)
    _check(service)  # its wake, at the same moment
    assert [r["symbol"] for r in _rows(e2e_client)] == ["AAPL"]


def test_a_watcher_deleted_during_its_check_leaves_no_row(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    made = _watch(e2e_client)
    tell = service._tell  # pyright: ignore[reportPrivateUsage]

    def deleted_meanwhile(*args: Any) -> None:  # the user deletes it while the check runs
        service.delete(made["id"])
        tell(*args)

    monkeypatch.setattr(service, "_tell", deleted_meanwhile)
    _check(service)
    assert _rows(e2e_client) == []


def test_a_failed_read_is_written_again_by_the_next_check(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    _watch(e2e_client)
    _check(service)
    real = service._watch_one  # pyright: ignore[reportPrivateUsage]

    def failing(*_a: object, **_k: object) -> None:
        raise ChartLabError("The provider hiccuped")

    monkeypatch.setattr(service, "_watch_one", failing)
    clock[0] += 300
    _check(service)
    assert _rows(e2e_client)[0]["state"] == "no_data"
    monkeypatch.setattr(service, "_watch_one", real)
    clock[0] += 300  # the same last bar: no new bar
    _check(service)
    assert _rows(e2e_client)[0]["state"] in ("met", "not_met")


def test_two_watchers_of_a_symbol_read_atr_off_their_own_bars(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    plain = _watch(e2e_client)
    wide = _watch(e2e_client)
    alerts = service._alerts  # pyright: ignore[reportPrivateUsage]
    held = alerts[wide["id"]]  # extended set past the API's check: AAPL 1D has no extended hours
    alerts[wide["id"]] = held.model_copy(
        update={"rule": held.rule.model_copy(update={"extended": True})}
    )
    bars = service._bars  # pyright: ignore[reportPrivateUsage]
    monkeypatch.setattr(bars, "has_extended_hours", lambda _info: False, raising=False)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    read = service._read  # pyright: ignore[reportPrivateUsage]

    def wider(symbol: str, rule: Any, interval: Interval, limit: int) -> Any:
        """An extended-hours read with wider bars than the session's (as pre-market's can be)."""
        got = read(symbol, rule, interval, limit)
        if not rule.extended:
            return got
        f = got.frame
        frame = BarFrame.from_columns(
            time=f.time, open=f.open, high=f.high + 1, low=f.low - 1, close=f.close, volume=f.volume
        )
        return replace(got, frame=frame)

    monkeypatch.setattr(service, "_read", wider)
    _check(service)
    atr = {r["alert_id"]: r["conditions"][0]["atr"] for r in _rows(e2e_client)}
    assert atr[plain["id"]] is not None
    assert atr[wide["id"]] is not None
    assert atr[plain["id"]] != pytest.approx(atr[wide["id"]])


def test_a_symbol_not_watched_is_refused(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    made = _watch(e2e_client)
    _check(service)
    got = e2e_client.put(f"/api/board/{made['id']}/FOO", json={"paused": True})
    assert got.status_code == 422
    held = e2e_client.put(f"/api/board/{made['id']}/AAPL", json={"muted": True})
    assert held.status_code == 200, held.text


# ------------------------------------------------------------------------- the event stream


def _ok() -> TelegramState:
    return TelegramState(state="ok")


def _row(key: str, state: str = "not_met") -> WatchRow:
    alert, symbol = key.split("|")
    return WatchRow(
        key=key, alert_id=alert, title="w", symbol=symbol, interval=Interval.D1,
        state=state,  # pyright: ignore[reportArgumentType]
    )  # fmt: skip


@pytest.fixture
def board(tmp_path: Path) -> Iterator[BoardService]:
    b = BoardService(
        BoardStore(tmp_path / "app.db"),
        None,
        resolve=lambda _: None,
        telegram=_ok,
        price_s=lambda: 1.0,
    )
    yield b
    b.close()


def _read(board: BoardService, last_id: str | None, n: int) -> list[tuple[str, str, Any]]:
    """The first ``n`` events of a subscriber: (name, id, data)."""

    async def run() -> list[tuple[str, str, Any]]:
        got: list[tuple[str, str, Any]] = []
        stream: AsyncGenerator[str] = events(board, last_id, flush_s=0, heartbeat_s=0.05)
        async for chunk in stream:
            if chunk.startswith(":"):
                if len(got) >= n:
                    break
                continue
            lines = dict(line.split(": ", 1) for line in chunk.strip().split("\n"))
            got.append((lines["event"], lines["id"], json.loads(lines["data"])))
            if len(got) >= n:
                break
        await stream.aclose()
        return got

    return asyncio.run(run())


def test_a_new_page_takes_a_snapshot_numbered_with_this_boot(board: BoardService) -> None:
    board.apply([_row("w1|AAPL"), _row("w1|MSFT")])
    ((name, eid, data),) = _read(board, None, 1)
    assert name == "snapshot"
    # The board's thread numbers Telegram's first state: before this read, or after it.
    assert eid in {f"{board.boot}:2", f"{board.boot}:3"}
    assert [r["key"] for r in data["rows"]] == ["w1|AAPL", "w1|MSFT"]
    assert data["telegram"] == {"state": "ok", "capped": False}


def test_changes_come_in_order_with_only_what_changed(board: BoardService) -> None:
    board.apply([_row("w1|AAPL"), _row("w1|MSFT")])
    board.apply([_row("w1|AAPL", "met")], ["w1|MSFT"])
    got = board.since(2)
    assert got is not None
    assert (got.seq, [r.key for r in got.rows], got.removed) == (4, ["w1|AAPL"], ["w1|MSFT"])
    assert got.rows[0].state == "met"
    board.apply([_row("w1|AAPL", "met")])  # the same row: not a change
    assert board.snapshot().seq == 4
    later = board.since(4)
    assert later is not None
    assert (later.rows, later.removed) == ([], [])


def test_a_reconnect_goes_on_after_its_number(board: BoardService) -> None:
    board.apply([_row("w1|AAPL"), _row("w1|MSFT")])
    seen = f"{board.boot}:2"
    board.apply([_row("w1|AAPL", "fired")], ["w1|MSFT"])
    ((name, eid, data),) = _read(board, seen, 1)
    assert name == "changes"
    # Telegram's first state is a change too, when the board's thread read it before this.
    assert eid == f"{board.boot}:{4 if data['telegram'] is None else 5}"
    assert [r["key"] for r in data["rows"]] == ["w1|AAPL"]
    assert data["removed"] == ["w1|MSFT"]


def test_a_reconnect_with_another_processes_number_takes_a_snapshot(board: BoardService) -> None:
    board.apply([_row("w1|AAPL")])
    assert resume_from(board, "0123456789ab:1") is None
    assert resume_from(board, f"{board.boot}:x") is None
    assert resume_from(board, f"{board.boot}:1") == 1
    ((name, _, _),) = _read(board, "0123456789ab:1", 1)
    assert name == "snapshot"
    ((name, _, _),) = _read(board, f"{board.boot}:99", 1)  # ahead of this process
    assert name == "snapshot"


def test_a_page_behind_the_removals_kept_takes_a_snapshot(
    board: BoardService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.data.board.KEPT", 4)
    board.apply([_row(f"w1|S{i}") for i in range(6)])
    board.apply([], [f"w1|S{i}" for i in range(6)])
    assert board.floor > 0
    assert board.since(1) is None
    ((name, _, data),) = _read(board, f"{board.boot}:1", 1)
    assert (name, data["rows"]) == ("snapshot", [])


def test_a_change_after_the_first_event_follows_it(board: BoardService) -> None:
    board.apply([_row("w1|AAPL")])

    async def run() -> list[str]:
        names: list[str] = []
        stream = events(board, None, flush_s=0, heartbeat_s=0.05)
        async for chunk in stream:
            if chunk.startswith("event: "):
                names.append(chunk.split("\n", 1)[0][7:])
                if len(names) == 1:
                    board.apply([_row("w1|MSFT")])
                else:
                    break
        await stream.aclose()
        return names

    assert asyncio.run(run()) == ["snapshot", "changes"]


def test_a_new_row_comes_with_its_feed(board: BoardService) -> None:
    board.apply([_row("w1|AAPL")])
    got = board.since(0)
    assert got is not None
    assert got.prices["AAPL"].feed == "delayed"  # no live feed: its delayed bars, at once


class FakeLive:
    """A live feed's subscribe (its rank kept) and since: seq 0 gives each symbol's last tick."""

    def __init__(self) -> None:
        self.ranks: list[int] = []

    @contextmanager
    def subscribe(self, symbols: Any, listener: Any, *, background: int = 0) -> Generator[None]:
        self.ranks.append(background)
        yield

    def since(self, seq: int, symbols: Any) -> tuple[int, list[Tick], Any]:
        ticks = [Tick(s, 1_700_000_000.0, 123.45, True, "2023-11-14") for s in symbols]
        return 9, ticks if seq == 0 else [], None

    def polled(self) -> list[str]:
        return []


def test_a_symbol_new_to_the_board_takes_its_last_tick_behind_the_alerts(tmp_path: Path) -> None:
    live = FakeLive()
    info = SymbolInfo(
        symbol="AAPL", display="AAPL", name="Apple", type="stock", group="S", exchange="NASDAQ"
    )
    board = BoardService(
        BoardStore(tmp_path / "app.db"),
        cast(Any, live),
        resolve=lambda _: info,
        telegram=_ok,
        price_s=lambda: 1.0,
    )
    try:
        board.apply([_row("w1|AAPL")])
        with ExitStack() as stack:  # a round that had read up to seq 9 before AAPL came
            board._round(stack, (), 9)  # pyright: ignore[reportPrivateUsage]
        assert live.ranks == [2]  # after the pages' (0) and the alerts' (1)
        price = board.snapshot().prices["AAPL"]
        assert (price.price, price.feed) == (123.45, "live")
    finally:
        board.close()


def test_a_row_stored_before_lk8_is_read_again_without_a_new_bar(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    """An upgraded app's rows have no groups nor what is still needed: the next check fills them
    in, nothing fires, and the one that fired on its last bar still says so."""
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    _watch(e2e_client)
    _check(service)
    board = _board(e2e_client)
    (held,) = board.snapshot().rows
    body = held.model_dump(mode="json")
    for new in ("groups", "needed"):
        del body[new]
    body |= {"pct": 1.0, "atr": 2.0, "state": "fired"}  # the row's own distance, until LK8
    for c in body["conditions"]:
        for new in ("depth", "gap", "sigma"):
            del c[new]
    old = WatchRow.model_validate_json(json.dumps(body))
    assert (old.groups, old.needed, len(old.conditions)) == ([], None, 1)
    board.apply([old])
    clock[0] += 600  # the next check, the same last bar
    assert _check(service) == []
    (row,) = board.snapshot().rows
    assert (row.state, row.bar) == ("fired", held.bar)
    assert row.conditions == held.conditions
    assert (row.groups, row.needed, row.deciding) == (held.groups, held.needed, held.deciding)
    seq = board.snapshot().seq
    clock[0] += 600
    assert _check(service) == []
    assert board.snapshot().seq == seq  # once


GATES: dict[str, Any] = {
    "indicators": [{"id": "sma", "params": {"length": 20}}, {"id": "rsi"}],
    "groups": [
        {"op": "score", "threshold": 2, "rows": [
            {"left": {"indicator": 1, "output": "rsi"}, "op": "lt", "right": {"value": 45},
             "weight": 1.5},
            {"left": {"field": "price"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}},
            {"left": {"field": "volume_ratio"}, "op": "gt", "right": {"value": 1.2},
             "weight": 0.5},
        ]},
        {"rows": [
            {"left": {"expr": "at_least(2, rsi(14) < 45, close > sma(20), close > open) and "
                              "not (close > sma(5) then rsi(14) > 50 within 5)"}},
            {"left": {"field": "regime"}, "op": "in", "right": {"values": [0, 1]}},
        ]},
    ],
}  # fmt: skip


def test_gates_and_expressions_are_opened_on_real_checks(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Over 60 checks: the rule holds exactly when nothing is needed, the parts of an expression
    follow its row, the blocking condition is one that stands in the way, and no board row failed
    (a failure is only logged)."""
    result = _daily(e2e_client)
    start = len(result.frame) - 60
    clock[0] = _after_close(result, start)
    _watch(e2e_client, filters=GATES)
    needed: set[int | None] = set()
    measured = 0
    for i in range(start, len(result.frame)):
        clock[0] = _after_close(result, i)
        _check(service)
        (row,) = _rows(e2e_client)
        conds = row["conditions"]
        assert [c["depth"] for c in conds] == [0, 0, 0, 0, 1, 2, 2, 2, 1, 2, 0]
        assert row["total"] == 5
        assert row["met"] == sum(1 for c in conds if c["depth"] == 0 and c["met"])
        holds = all(g["met"] for g in row["groups"])
        assert (row["needed"] == 0) is holds
        assert (row["deciding"] is None) is holds
        needed.add(row["needed"])
        if not holds:
            blocking = conds[row["deciding"]]
            assert blocking["label"] not in ("all of", "any of", "not")
            measured += blocking["sigma"] is not None
        score = row["groups"][0]["score"]
        assert score == sum(w for c, w in zip(conds, (1.5, 1, 0.5), strict=False) if c["met"])
        assert row["groups"][0]["met"] is (score >= 2)
    assert len(needed) >= 3, needed
    assert measured > 10
    assert "board row failed" not in caplog.text
