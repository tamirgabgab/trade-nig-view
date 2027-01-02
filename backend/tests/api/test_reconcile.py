"""Reconciliation (AG3): a live account's journal against a run on the final data, each planted
difference caught with its reason (a provisional bar revised, a halt, a corporate action, a
missing bar, a late decision; one that fits none unexplained, a consequence following its cause),
and the fills against a fake SIP tape: the shortfall by hand, the limit orders' verdicts, the
proposed cost. No network: the fixtures and a fake tape."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import date
from statistics import fmean
from typing import Any, cast

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.agent import accounts as acc
from app.agent import reconcile as rec
from app.agent.journal import Journal, JournalRow, SeenBar
from app.agent.service import AgentService
from app.api import agents as agents_api
from app.api.agents import Desk
from app.data.bar_service import BarService, BarsResult
from app.data.halts import FROZEN
from app.data.providers.base import ProviderError
from app.data.seconds import Trades
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo
from tests.api import test_accounts as live  # the AG2 harness: a fake clock, bars served by it
from tests.api.test_accounts import Clock
from tests.api.test_versions import raise_sma

_at = live._at  # pyright: ignore[reportPrivateUsage]
_closes = live._closes  # pyright: ignore[reportPrivateUsage]
_open = live._open  # pyright: ignore[reportPrivateUsage]
_state = live._state  # pyright: ignore[reportPrivateUsage]
clock = live.clock  # the fixtures
model = live.model

FIRST, LAST = date(2026, 11, 2), date(2026, 11, 13)
Change = Callable[[str, BarsResult, bool], BarsResult]


class FakeTape:
    """A tape quoting ``bid`` and ``ask`` at every moment; ``pages`` its trades, page by page."""

    def __init__(self, bid: float = 0.0, ask: float = 0.0, down: str = "") -> None:
        self.bid, self.ask, self.down = bid, ask, down  # down: the symbol whose quotes fail
        self.asked: list[int] = []
        self.pages: list[Trades] = []
        self.read = 0  # pages handed out

    def quote(self, info: SymbolInfo, at: int) -> tuple[float, float] | None:
        self.asked.append(at)
        if info.symbol == self.down:
            raise ProviderError("Alpaca request failed: timed out")
        return (self.bid, self.ask) if self.ask else None

    def trades(self, info: SymbolInfo, first: int, last: int) -> Iterator[Trades]:
        for page in self.pages:
            self.read += 1
            yield page

    def splits(self, info: SymbolInfo, days: IntArray) -> FloatArray:
        return np.ones(len(days))


def _trades(prices: list[float], sizes: list[float], at: int = 0) -> Trades:
    n = len(prices)
    return Trades(
        time_ns=np.arange(n, dtype=np.int64) * 1_000_000_000 + at * 1_000_000_000,
        price=np.array(prices, dtype=np.float64),
        size=np.array(sizes, dtype=np.float64),
        combo=np.zeros(n, dtype=np.int64),
        combos=(("C", ()),),
    )


def _desk(api: TestClient, tape: rec.Tape | None = None) -> Desk:
    s = _state(api)
    return Desk(
        s.agents, s.agent_journal, s.strategies, s.bar_service, s.python_strategies,
        s.spread_profiles, tape,
    )  # fmt: skip


def _plant(api: TestClient, monkeypatch: pytest.MonkeyPatch, change: Change) -> None:
    """``change`` each symbol's bars as served: ``live`` a run's (no ``until``), else the final
    run's (as known at its cursor's session)."""
    service = cast(BarService, _state(api).bar_service)
    served = service.get_bars  # the clock fixture's

    def planted(symbol: str, interval: Any, **kwargs: Any) -> BarsResult:
        live = kwargs.get("until") is None
        return change(symbol, served(symbol, interval, **kwargs), live)

    monkeypatch.setattr(service, "get_bars", planted)


def _live(api: TestClient, clock: Clock, skip: tuple[int, ...] = ()) -> tuple[str, list[int]]:
    """A Position account stepped at each close of FIRST..LAST (16 minutes after, its bars
    final), but the closes in ``skip`` (the app closed): its id and the closes."""
    account = _open(api)["id"]
    service = AgentService(_desk(api), _state(api).agent_notes, _state(api).agent_boards,
                           clock=clock, thread=False)  # fmt: skip
    closes = _closes(FIRST, LAST)
    for k, close in enumerate(closes):
        if k not in skip:
            clock.now = _at(close + acc.FINAL_S)
            service.step()
    return account, closes


def _reconcile(
    api: TestClient, clock: Clock, account: str, tape: rec.Tape | None = None
) -> rec.Report:
    clock.now = _at(_closes(LAST, LAST)[0] + 3 * 3600)
    return agents_api.reconcile(_desk(api, tape), account, clock.now)


def _whole(api: TestClient, clock: Clock, account: str) -> Any:
    """The account's run on the bars as they are (unplanted), to its last close."""
    state = _state(api)
    found = state.agents.get(account)
    started = agents_api.started_of(found[1])
    assert started is not None
    clock.now = _at(_closes(LAST, LAST)[0] + 3 * 3600)
    return agents_api.run_agent(
        agents_api.AgentDefinition.model_validate(found[1]["definition"]), started.strategies,
        _closes(LAST, LAST)[0], False, state.bar_service, state.python_strategies,
        state.spread_profiles, [],
    )  # fmt: skip


def _fill_day(api: TestClient, clock: Clock, account: str, symbol: str, k: int = 0) -> int:
    """The bar time of ``symbol``'s ``k``-th entry fill in the unplanted run."""
    whole = _whole(api, clock, account)
    fills = [
        e.bar_time
        for e in whole.events
        if e.kind == "fill" and e.action == "entry" and e.symbol == symbol
    ]
    assert len(fills) > k, f"{symbol} has no entry fill {k} in the fixtures' weeks"
    return int(fills[k])


def _symbol(d: rec.Difference) -> str | None:
    row = d.journal or d.final
    return None if row is None else row.symbol


def _both(d: rec.Difference) -> tuple[JournalRow, JournalRow]:
    assert d.journal is not None, d
    assert d.final is not None, d
    return d.journal, d.final


def test_on_the_same_bars_every_decision_is_the_same(
    api: TestClient, clock: Clock, model: str
) -> None:
    account, _ = _live(api, clock)
    report = _reconcile(api, clock, account)
    rows = api.get(f"/api/agents/{account}/journal").json()
    events = [r for r in rows if r["kind"] in ("order", "fill")]
    assert events
    assert (report.same, report.differences, report.unexplained) == (len(events), [], 0)
    assert report.cursor == _closes(LAST, LAST)[0]  # the last run's: before now minus 16 minutes
    # Each run wrote the span it read, and the bars it read once each (Position: final bars).
    runs = [r for r in rows if r["kind"] == "run"]
    assert all(set(r["detail"]["seen"]) == {"AAPL 1D", "SPY 1D", "MSFT 1D"} for r in runs)
    journal = cast(Journal, _state(api).agent_journal)
    seen = journal.seen(account, "AAPL", "1D")
    assert len({b.bar_time for b in seen}) == len(seen)  # nothing twice
    assert not any(b.provisional for b in seen)
    # Kept beside the journal: read back, never rewriting it.
    assert api.get(f"/api/agents/{account}/reconcile").json()["same"] == report.same
    assert api.get(f"/api/agents/{account}/journal").json() == rows
    # No tape (no Alpaca keys here): every fill says so.
    assert report.fills
    assert all(f.note == rec.NO_TAPE and f.quote is None for f in report.fills)
    assert report.tape is False


def test_a_provisional_bar_revised_by_sip_is_revised_and_its_consequences_follow(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account, _ = _live_planted(api, clock, monkeypatch, "revised")
    report = _reconcile(api, clock, account)
    assert report.differences
    first = report.differences[0]
    assert (first.reason, first.follows, _symbol(first)) == (
        "revised", None, "AAPL",
    )  # fmt: skip
    assert first.what == "changed"  # the fill's price: the provisional open, not the final one
    j, f = _both(first)
    assert j.price != f.price
    # Everything after it is its own revision or follows one: nothing unexplained.
    assert report.unexplained == 0
    assert all(d.reason == "revised" for d in report.differences)
    assert any(d.reason == "revised" and d.follows is None for d in report.differences)


def _live_planted(
    api: TestClient,
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
    what: str,
    planted: str = "AAPL",
) -> tuple[str, list[int]]:
    """A live account whose runs read one planted change of ``planted``'s bars at its first
    entry fill's bar (the final data is the fixtures'). Not the first symbol for a missing bar:
    the service waits for the first symbol's bar to run at all (then the decisions are late)."""
    account = _open(api)["id"]
    day = _fill_day(api, clock, account, planted)

    def change(symbol: str, bars: BarsResult, live: bool) -> BarsResult:
        f = bars.frame
        if not live or symbol != planted or not len(f) or int(f.time[-1]) != day:
            return bars
        if what == "missing":
            return replace(bars, frame=f.take(slice(0, len(f) - 1)))
        o = f.open.copy()
        o[-1] *= 1.01
        frame = replace(f, open=o, high=np.maximum(f.high, o))
        return replace(bars, frame=frame, provisional_from=day if what == "revised" else None)

    _plant(api, monkeypatch, change)
    service = AgentService(_desk(api), _state(api).agent_notes, _state(api).agent_boards,
                           clock=clock, thread=False)  # fmt: skip
    closes = _closes(FIRST, LAST)
    for close in closes:
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    return account, closes


def test_a_missing_bar_is_a_missing_bar(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account, _ = _live_planted(api, clock, monkeypatch, "missing", "MSFT")
    report = _reconcile(api, clock, account)
    assert report.differences
    first = report.differences[0]
    assert (first.reason, first.follows, _symbol(first)) == (
        "missing_bar", None, "MSFT",
    )  # fmt: skip
    assert first.what == "final_only"  # the run had no bar: the journal took nothing then
    assert report.unexplained == 0


def test_a_final_bar_changed_after_the_run_read_it_final_is_unexplained(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account, _ = _live_planted(api, clock, monkeypatch, "final")  # read final, not as served
    report = _reconcile(api, clock, account)
    assert report.differences
    first = report.differences[0]
    assert (first.reason, first.follows, first.evidence) == ("unexplained", None, "")
    assert report.unexplained >= 1


@pytest.mark.parametrize("taken", [True, False], ids=["a run took it", "no run yet"])
def test_a_decision_from_before_a_new_formula_says_so_and_stays_unexplained(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch, taken: bool
) -> None:
    account = _open(api)["id"]
    service = AgentService(_desk(api), _state(api).agent_notes, _state(api).agent_boards,
                           clock=clock, thread=False)  # fmt: skip
    closes = _closes(FIRST, LAST)
    for k, close in enumerate(closes):
        if taken and k == len(closes) - 2:
            raise_sma(monkeypatch, moves=True)
        clock.now = _at(close + acc.FINAL_S)
        service.step()
    if not taken:
        raise_sma(monkeypatch, moves=True)
    report = _reconcile(api, clock, account)
    assert report.unexplained == len(report.differences) > 0  # said, not guessed
    evidence = {d.evidence for d in report.differences}
    assert evidence == {"Decided before a formula changed: sma 1 → 2"}


def test_a_decision_from_before_versions_were_recorded_says_so() -> None:
    run = rec._Run  # pyright: ignore[reportPrivateUsage]
    runs = [run(2, 1, None, {}), run(4, 2, None, {"engine": 1}), run(6, 3, None, {"engine": 2})]
    ev = rec.Evidence({}, {}, runs, {"engine": 2})
    row = _row("AAPL", 1, 10)
    assert [ev.older(row.model_copy(update={"seq": k}), None) for k in (1, 3, 5)] == [
        "Decided before the versions of the formulas were recorded",
        "Decided before a formula changed: engine 1 → 2",
        "",
    ]


def test_a_halt_on_the_fill_bar_is_a_halt(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account, _ = _live(api, clock)
    day = _fill_day(api, clock, account, "AAPL")

    def change(symbol: str, bars: BarsResult, live: bool) -> BarsResult:
        f = bars.frame
        i = int(np.searchsorted(f.time, day))
        if live or symbol != "AAPL" or i >= len(f) or int(f.time[i]) != day:
            return bars
        halt = np.full((len(f), 4), np.nan) if f.halt is None else f.halt.copy()
        halt[:, :2] = np.nan_to_num(halt[:, :2])
        halt[i, FROZEN] = 1.0  # the whole session halted: nothing fills there
        return replace(bars, frame=replace(f, halt=halt))

    _plant(api, monkeypatch, change)
    report = _reconcile(api, clock, account)
    assert report.differences
    first = report.differences[0]
    assert (first.reason, first.follows, _symbol(first)) == (
        "halt", None, "AAPL",
    )  # fmt: skip
    assert report.unexplained == 0


def test_a_dividend_after_the_rows_is_a_corporate_action(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account, closes = _live(api, clock)
    ex = closes[-1]  # every bar before it rescaled: a dividend gone ex after the rows were written
    k = 0.995

    def change(symbol: str, bars: BarsResult, live: bool) -> BarsResult:
        f = bars.frame
        if live or symbol != "MSFT":
            return bars
        scale = np.where(f.time < ex - 86_400, k, 1.0)
        return replace(
            bars,
            frame=replace(
                f, open=f.open * scale, high=f.high * scale, low=f.low * scale,
                close=f.close * scale, adj_close=f.adj_close * scale,
            ),
        )  # fmt: skip

    _plant(api, monkeypatch, change)
    report = _reconcile(api, clock, account)
    primary = [d for d in report.differences if d.follows is None]
    assert primary
    msft = [d for d in primary if _symbol(d) == "MSFT"]
    assert msft
    assert all(d.reason == "corporate_action" for d in msft)
    priced = [d for d in msft if d.journal and d.final and d.journal.price]
    assert priced
    for d in priced:
        j, f = _both(d)
        assert (f.price or 0.0) / (j.price or 1.0) == pytest.approx(k, rel=1e-9)
    assert report.unexplained == 0


def test_a_decision_taken_late_is_late(api: TestClient, clock: Clock, model: str) -> None:
    account, _ = _live(api, clock, skip=(3, 4, 5))  # closed three sessions: taken at the sixth
    report = _reconcile(api, clock, account)
    late = [d for d in report.differences if d.what == "late"]
    assert late
    assert all(d.reason == "late" and d.journal and d.final for d in late)
    assert all(rec.same(*_both(d)) for d in late)
    assert report.differences == late  # the same bars: nothing else differs
    assert report.unexplained == 0


def test_the_shortfall_against_a_fake_tape_by_hand(
    api: TestClient, clock: Clock, model: str
) -> None:
    account, _ = _live(api, clock)
    tape = FakeTape(bid=99.0, ask=101.0)
    report = _reconcile(api, clock, account, tape)
    assert report.tape
    service = cast(BarService, _state(api).bar_service)
    for f in report.fills:
        assert f.kind == "open"  # Position: market orders at the next open
        info = service.resolve(f.symbol)
        daily = service.daily(info).frame
        day = f.bar_time // SECONDS_PER_DAY
        days: IntArray = daily.time // SECONDS_PER_DAY
        i = int(np.searchsorted(days, day, side="right")) - 1
        c = float(daily.adj_close[i]) / float(daily.close[i])  # f_d; F_d = 1 (no split)
        q = (101.0 if f.buy else 99.0) * c
        s = 1 if f.buy else -1
        assert f.quote == pytest.approx(q, rel=1e-12)
        assert f.shortfall == pytest.approx(s * (q - f.price) / f.price * 1e4, rel=1e-9)
        assert f.assumed == pytest.approx(1.0)  # the Position account's slippage, 1 bps
        # One second after the session's 09:30 open (14:30 UTC in November).
        assert f.moment == f.bar_time + 14 * 3600 + 30 * 60 + 1
    asked = len(tape.asked)
    assert asked == len(report.fills)
    # A second report asks nothing again: each quote is kept.
    again = agents_api.reconcile(_desk(api, tape), account, clock.now)
    assert len(tape.asked) == asked
    assert [f.quote for f in again.fills] == [f.quote for f in report.fills]
    row = next(r for r in again.costs.rows if r.kind == "open")
    measured = [rec._measured(f) for f in again.fills]  # pyright: ignore[reportPrivateUsage] - by hand
    assert row.measured == pytest.approx(fmean(measured), rel=1e-12)
    assert row.fills == len(again.fills)


def test_the_measured_slippage_prices_the_fill_at_the_quote() -> None:
    """By hand: a buy whose reference is 100, the engine's slippage 1 bps (100.01), the ask
    100.05: the shortfall is (100.05 - 100.01) / 100.01, the slippage measured 5 bps exactly."""
    check = rec.FillCheck(
        strategy="s", symbol="X", interval=Interval.D1, bar_time=0, action="entry", buy=True,
        kind="open", price=100.01, assumed=1.0, quote=100.05,
        shortfall=(100.05 - 100.01) / 100.01 * 1e4,
    )  # fmt: skip
    assert rec._measured(check) == pytest.approx(5.0, rel=1e-9)  # pyright: ignore[reportPrivateUsage]
    sale = check.model_copy(update={"buy": False, "price": 99.99, "quote": 99.97,
                                    "shortfall": -(99.97 - 99.99) / 99.99 * 1e4})  # fmt: skip
    assert rec._measured(sale) == pytest.approx(3.0, rel=1e-9)  # pyright: ignore[reportPrivateUsage]
    # 20 fills that pay the slippage: a proposal, their mean; never below 0.
    fills = [check] * 12 + [sale] * 8
    costs = rec.costs(rec.ProfileId.POSITION, fills)
    assert costs.proposed == pytest.approx((12 * 5 + 8 * 3) / 20, rel=1e-9)
    assert costs.rows[0].median == pytest.approx(5.0)
    assert rec.costs(rec.ProfileId.POSITION, fills[:19]).proposed is None
    better = [check.model_copy(update={"quote": 99.0, "shortfall": -100.0})] * 20
    assert rec.costs(rec.ProfileId.POSITION, better).proposed == 0.0


def test_the_tape_check_of_a_limit_order(api: TestClient, clock: Clock, model: str) -> None:
    account, _ = _live(api, clock)
    whole = _whole(api, clock, account)
    r = whole.sleeves[0]
    check = rec.TapeCheck(
        strategy=r.frozen.name, symbol=r.info.symbol, interval=r.interval, placed=0, buy=True,
        price=100.0, ended="filled", bars=1, verdict="not_checked",
    )  # fmt: skip
    one = range(len(r.frame) - 1, len(r.frame))
    tape = FakeTape()

    def verdict(*pages: Trades) -> rec.TapeCheck:
        tape.pages = list(pages)
        return rec._through(check, r, one, tape, lambda _r, _t: 1.0)  # pyright: ignore[reportPrivateUsage]

    through = verdict(_trades([100.5, 99.9, 99.5, 100.0], [10, 300, 200, 50]))
    assert (through.verdict, through.beyond) == ("through", 500.0)  # strictly below a buy's limit
    assert verdict(_trades([100.5, 100.0], [10, 40])).verdict == "touched"
    assert verdict(_trades([100.5, 100.2], [10, 40])).verdict == "not_reached"
    # More pages than read: not checked, the scan stopped at the cap.
    tape.read = 0
    capped = verdict(*[_trades([100.5], [1])] * (rec.MAX_PAGES + 5))
    assert (capped.verdict, tape.read) == ("not_checked", rec.MAX_PAGES)
    # Through within the cap still says through (with what it read).
    late_through = verdict(*[_trades([100.5], [1])] * 3, _trades([99.0], [7]))
    assert (late_through.verdict, late_through.beyond) == ("through", 7.0)


def test_the_seen_table_is_append_only_and_goes_with_its_agent(
    api: TestClient, clock: Clock, model: str
) -> None:
    account, _ = _live(api, clock)
    journal = cast(Journal, _state(api).agent_journal)
    assert journal.seen(account, "AAPL", "1D")
    conn = journal._conn  # pyright: ignore[reportPrivateUsage] - its guards
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("UPDATE agent_seen SET close = 0 WHERE agent = ?", (account,))
    with pytest.raises(sqlite3.DatabaseError, match="with their agent"):
        conn.execute("DELETE FROM agent_seen WHERE agent = ?", (account,))
    _reconcile(api, clock, account)
    assert journal.report(account) is not None
    agents = _state(api).agents
    agents.delete(account, agents.get(account)[0])
    assert journal.seen(account, "AAPL", "1D") == []
    assert journal.report(account) is None


def test_a_bar_is_recorded_again_only_when_it_changed() -> None:
    bar = SeenBar(0, "X", "5m", 60, 1.0, 2.0, 0.5, 1.5, float("nan"), provisional=True)
    assert bar.same(replace(bar, run=7))  # NaN volume the same as NaN
    assert not bar.same(replace(bar, provisional=False))
    assert not bar.same(replace(bar, close=1.5000001))


def test_the_service_reconciles_each_account_once_a_session_after_its_close(
    api: TestClient, clock: Clock, model: str
) -> None:
    account = _open(api)["id"]
    service = AgentService(_desk(api), _state(api).agent_notes, _state(api).agent_boards,
                           clock=clock, thread=False)  # fmt: skip
    closes = _closes(FIRST, LAST)
    made: list[int] = []
    for close in closes[:4]:
        clock.now = _at(close + acc.FINAL_S - 60)
        service.step()
        made.append(service.reconcile_due())  # the day's bars not final yet
        clock.now = _at(close + acc.FINAL_S)
        held = api.get(f"/api/agents/{account}/reconcile").json()
        service.step()  # Update now's: it never waits on a reconciliation
        assert api.get(f"/api/agents/{account}/reconcile").json() == held
        made.append(service.reconcile_due())
        clock.now = _at(close + acc.FINAL_S + 1800)
        service.step()
        made.append(service.reconcile_due())  # done today
    assert made == [0, 1, 0] * 4
    held = agents_api.Report.model_validate(api.get(f"/api/agents/{account}/reconcile").json())
    assert held.cursor == closes[3]


def test_a_replay_has_nothing_to_reconcile(api: TestClient, clock: Clock, model: str) -> None:
    body = {
        "name": "replay",
        "definition": {"profile": "position", "strategies": [{"strategy": model,
                       "symbols": ["AAPL"]}], "start": "2026-11-02", "end": "2026-11-13",
                       "mode": "replay"},
    }  # fmt: skip
    agent = api.post("/api/agents", json=body).json()["id"]
    r = api.post(f"/api/agents/{agent}/reconcile")
    assert (r.status_code, r.json()["code"]) == (422, "invalid_agent")
    assert api.get(f"/api/agents/{agent}/reconcile").json() is None


def test_a_tape_error_leaves_that_fill_unchecked_and_asked_again(
    api: TestClient, clock: Clock, model: str
) -> None:
    account, _ = _live(api, clock)
    report = _reconcile(api, clock, account, FakeTape(bid=99.0, ask=101.0, down="MSFT"))
    msft = [f for f in report.fills if f.symbol == "MSFT"]
    assert msft
    assert all(f.quote is None and not f.checked for f in msft)
    assert all((f.note or "").startswith("Not checked: Alpaca request failed") for f in msft)
    assert all(f.quote is not None for f in report.fills if f.symbol != "MSFT")
    tape = FakeTape(bid=99.0, ask=101.0)
    again = agents_api.reconcile(_desk(api, tape), account, clock.now)
    assert len(tape.asked) == len(msft)  # only the fills the error left
    assert all(f.quote is not None for f in again.fills)


def _row(symbol: str, side: int, units: float) -> JournalRow:
    return JournalRow(kind="fill", strategy="s", symbol=symbol, interval="1D", bar_time=0,
                      action="entry", side=side, units=units, price=100.0, at="open")  # fmt: skip


def test_a_difference_in_another_sleeve_follows_only_through_its_size() -> None:
    cause = rec.Difference(n=1, what="changed", reason="revised", journal=_row("AAPL", 1, 10),
                           final=_row("AAPL", 1, 11))  # fmt: skip
    sized = rec._cause([cause], "changed", _row("MSFT", 1, 5), _row("MSFT", 1, 6))  # pyright: ignore[reportPrivateUsage]
    assert sized is cause
    turned = rec._cause([cause], "changed", _row("MSFT", 1, 5), _row("MSFT", -1, 5))  # pyright: ignore[reportPrivateUsage]
    assert turned is None  # the side: no equity moves it
    alone = rec._cause([cause], "journal_only", _row("MSFT", 1, 5), None)  # pyright: ignore[reportPrivateUsage]
    assert alone is None
    own = rec._cause([cause], "journal_only", _row("AAPL", 1, 5), None)  # pyright: ignore[reportPrivateUsage]
    assert own is cause  # its own sleeve: any difference after
