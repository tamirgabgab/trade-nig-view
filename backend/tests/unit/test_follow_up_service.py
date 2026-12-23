"""NT4's follow-up service on bars built here: a firing's trade waits for the next bar's open,
plays to its horizon, exits on a watcher's exit condition, replays to the same result in one step
or many, sends its check-ins and its exit as lines (never buy or sell; the money switch), a
research trade only its exit; a firing while open is counted; one symbol's fault is a note; and
1,000 open trades on 1m bars within NT2's five seconds."""

from __future__ import annotations

import math
import time
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.backtest.market import close_times
from app.data.alerts import Alert, Fired, ResearchFeed
from app.data.bar_service import AFTER_HOURS_S, PRE_MARKET_S, BarsResult
from app.data.follow_ups import FollowUpService, Line
from app.data.live import Tick
from app.data.spread_profile import SpreadCurve
from app.data.trading_calendar import nyse_hours
from app.errors import ChartLabError
from app.models.bars import BarFrame, Interval, date_to_ts
from app.models.settings import AppSettings
from app.models.symbols import SymbolInfo
from app.storage.follow_ups import FollowUps
from tests.conftest import Budget

US = SymbolInfo(symbol="AAPL", display="AAPL", name="A", type="stock", group="S", exchange="NASDAQ")
ABOVE = {
    "indicators": [{"id": "sma", "params": {"length": 20}}],
    "groups": [{"op": "and", "rows": [
        {"left": {"field": "price"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}},
    ]}],
}  # fmt: skip
COST = AppSettings().backtests.cost_pct / 100
HALF = AppSettings().notifications.follow_up.spread_us_pct / 100


def _days(n: int, first: str = "2026-10-01") -> np.ndarray:
    days = nyse_hours()[0]
    i = int(np.searchsorted(days, date.fromisoformat(first).toordinal() - 719_163))
    return days[i : i + n] * 86_400


def _frame(times: np.ndarray, opens: list[float] | None = None) -> BarFrame:
    o = np.asarray(opens if opens is not None else 100 + np.arange(len(times)), dtype=float)
    c = o + 0.5
    return BarFrame.from_columns(times, o, c + 1, o - 1, c)


class FakeBars:
    """The bar service's reads the follow-ups make, on frames revealed up to the clock (a bar is
    seen once it opened)."""

    def __init__(self, frames: dict[tuple[str, Interval], BarFrame], clock: list[float]) -> None:
        self.frames, self.clock = frames, clock
        self.infos = {s: US.model_copy(update={"symbol": s, "display": s}) for s, _ in frames}

    def resolve(self, symbol: str) -> SymbolInfo:
        if symbol not in self.infos:
            raise ChartLabError(f"Unknown {symbol}")
        return self.infos[symbol]

    def get_bars(
        self,
        symbol: str,
        interval: Interval,
        *,
        start: date | None = None,
        limit: int = 5000,
        **_: Any,
    ) -> BarsResult:
        if symbol == "BAD":
            raise ChartLabError("no bars")
        frame = self.frames[(symbol, interval)]
        frame = frame.take(frame.time < self.clock[0])
        if start is not None:
            frame = frame.take(frame.time >= date_to_ts(start))
        return BarsResult(
            symbol=self.resolve(symbol),
            interval=interval,
            adjusted=False,
            frame=frame.take(slice(-limit, None)),
            has_more_before=False,
            source="cache",
            stale=False,
        )

    def daily(self, info: SymbolInfo) -> Any:
        if (info.symbol, Interval.D1) not in self.frames:
            raise ChartLabError("no daily bars")
        return SimpleNamespace(frame=self.frames[(info.symbol, Interval.D1)])


def _settings(**notify: Any) -> AppSettings:
    base = AppSettings().model_dump(mode="json")
    base["notifications"] |= notify
    return AppSettings.model_validate(base)


def _watcher(plan: dict[str, Any] | None = None, *, research: bool = False, **rule: Any) -> Alert:
    body: dict[str, Any] = {
        "symbol": "AAPL",
        "title": "Moving averages lined up",
        "trigger": "every",
        "rule": {"kind": "watcher", "filters": ABOVE, **rule},
        "id": "w1",
        "created_at": 0.0,
    }
    if plan is not None:
        body["follow_up"] = plan
    if research:
        body["rule"]["scope"] = {"universe": "research"}
    alert = Alert.model_validate(body)
    return alert


def _closes(times: np.ndarray, i: int) -> float:
    return float(close_times(times[i : i + 1], Interval.D1, US)[0])


def _fired(alert: Alert, times: np.ndarray, k: int, seq: int = 1, symbol: str = "AAPL") -> Fired:
    day = str(np.datetime64(int(times[k]), "s").astype("datetime64[D]"))
    return Fired(
        seq=seq,
        alert_id=alert.id,
        symbol=symbol,
        title=f"{alert.title}: values",
        time=_closes(times, k) + 60,
        price=100.0,
        bar=day,
        kind="watcher",
    )


@pytest.fixture
def setup(tmp_path: Path) -> Any:
    times = _days(40)
    clock = [0.0]
    bars = FakeBars(
        {("AAPL", Interval.D1): _frame(times), ("SPY", Interval.D1): _frame(times)}, clock
    )
    sent: list[Line] = []
    kept: list[Line] = []
    box: list[AppSettings] = [_settings(follow_up={"check_ins": []})]
    service = FollowUpService(
        FollowUps(tmp_path / "app.db"),
        bars,  # pyright: ignore[reportArgumentType]
        settings=lambda: box[0],
        send=sent.extend,
        kept=kept.extend,
        clock=lambda: clock[0],
    )
    yield SimpleNamespace(
        times=times, clock=clock, bars=bars, sent=sent, kept=kept, box=box, s=service
    )
    service.close()


def _step(x: Any, at: float) -> None:
    x.clock[0] = at
    assert x.s.step(at, time.monotonic() + 30, True)


def _net(entry: float, exit_: float, sign: int = 1, half: float = HALF) -> float:
    """The engine's net return by hand: fills moved by half the spread, commission each side."""
    e = entry * (1 + sign * half)
    x = exit_ * (1 - sign * half)
    return sign * (x - e) / entry - COST * (e + x) / entry


def test_the_entry_is_the_next_bars_open_and_the_horizon_closes_it(setup: Any) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 3})
    x.s.fired([(_fired(alert, times, 20), alert)])
    (t,) = x.s.trades()
    assert (t.state, t.entry, t.benchmark) == ("waiting", None, "SPY")
    _step(x, _closes(times, 20) + 120)  # bar 21 has not opened
    assert x.s.trades()[0].state == "waiting"
    _step(x, _closes(times, 21) + 60)
    t = x.s.trades()[0]
    o = 100 + np.arange(40)
    assert (t.state, t.entry, t.entry_time) == ("open", o[21], int(times[21]))
    assert t.gross == pytest.approx((o[21] + 0.5) / o[21] - 1, rel=1e-12)
    assert t.spread == "assumed"
    assert t.spread_pct == pytest.approx(HALF * 100)
    _step(x, _closes(times, 23) + 60)
    t = x.s.trades()[0]
    exit_ = o[23] + 0.5
    assert (t.state, t.code, t.exit_price) == ("closed", "neither", pytest.approx(exit_))
    assert t.gross == pytest.approx(exit_ / o[21] - 1, rel=1e-12)
    assert t.net == pytest.approx(_net(o[21], exit_), rel=1e-9)
    assert t.r_net is None  # no stop: no R
    assert t.hold == pytest.approx(t.net, rel=1e-9)  # a long: buy-and-hold over its window
    assert t.bench_return == pytest.approx(exit_ / o[21] - 1, rel=1e-12)  # SPY: the same bars
    assert t.best == pytest.approx((o[23] + 1.5) / o[21] - 1, rel=1e-12)
    assert t.worst == pytest.approx(120 / 121 - 1, rel=1e-12)  # the entry bar's low, after its open


class FlatTable:
    """Every symbol's spread table: 0.20 % at any time of a regular session."""

    def request(self, info: SymbolInfo) -> None:
        pass

    def curve(self, info: SymbolInfo, column: str) -> SpreadCurve:
        ends, bps = np.array([0.0, 23_400.0]), np.array([20.0, 20.0])
        return SpreadCurve(
            "quoted", ends, bps, np.array([2026]), np.array([1.0]), sessions=20, as_of=0
        )


@pytest.mark.parametrize(
    ("fired", "spread", "half"),
    [(-3600, "assumed", HALF), (3600, "measured", 0.001), (27_000, "assumed", HALF)],
    ids=["pre-market", "regular hours", "after hours"],
)
def test_an_entry_outside_the_regular_hours_pays_the_assumed_spread(
    tmp_path: Path, fired: int, spread: str, half: float
) -> None:
    """A table is sampled in the regular hours only: its 0 outside them measures nothing."""
    _, opens, closes = nyse_hours()
    k = int(np.searchsorted(opens, date_to_ts(date(2026, 12, 1))))
    times = np.arange(opens[k] - PRE_MARKET_S, closes[k] + AFTER_HOURS_S, 1800, dtype=np.int64)
    clock = [float(times[-1]) + 3600]
    one = _frame(times)
    service = FollowUpService(
        FollowUps(tmp_path / "app.db"),
        FakeBars({("AAPL", Interval.MIN30): one, ("SPY", Interval.MIN30): one}, clock),  # pyright: ignore[reportArgumentType]
        spreads=FlatTable(),  # pyright: ignore[reportArgumentType]
        clock=lambda: clock[0],
    )
    at = int(opens[k]) + fired
    alert = _watcher({"horizon": 2}, interval="30m", extended=True)
    service.fired([(Fired(seq=1, alert_id="w1", symbol="AAPL", title="t", time=at + 1860.0,
                          bar=at, kind="watcher"), alert)])  # fmt: skip
    assert service.step(clock[0], time.monotonic() + 30, True)
    (t,) = service.trades()
    service.close()
    i = int(np.searchsorted(times, at)) + 1
    assert (t.state, t.entry_time, t.spread) == ("closed", int(times[i]), spread)
    assert t.spread_pct == pytest.approx(100 * half)
    assert t.net == pytest.approx(_net(one.open[i], one.close[i + 1], half=half), rel=1e-9)


def test_one_step_or_many_give_the_same_trade(setup: Any, tmp_path: Path) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 8, "stop": {"kind": "percent", "value": 20}})
    x.s.fired([(_fired(alert, times, 10), alert)])
    for i in range(11, 19):
        _step(x, _closes(times, i) + 60)
    many = x.s.trades()[0]
    other = FollowUpService(
        FollowUps(tmp_path / "other.db"),
        x.bars,
        settings=lambda: x.box[0],
        clock=lambda: x.clock[0],
    )
    other.fired([(_fired(alert, times, 10), alert)])
    other.step(x.clock[0], time.monotonic() + 30, True)  # a restart long after the horizon
    one = other.trades()[0]
    other.close()
    keys = ("state", "code", "entry", "exit_time", "exit_price", "gross", "net", "r_net", "best")
    assert {k: getattr(one, k) for k in keys} == {k: getattr(many, k) for k in keys}
    assert many.state == "closed"
    assert many.r_net is not None


def test_the_exit_condition_goes_out_at_the_next_open(setup: Any) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 10, "exit": "rule_false"}, filters=ABOVE)
    x.s.fired([(_fired(alert, times, 20), alert)])
    flags = np.zeros(len(times), dtype=np.bool_)
    flags[19] = True  # before the entry: not this trade's
    flags[23] = True
    x.s.exits(alert.id, "AAPL", times, {"long": flags})
    _step(x, _closes(times, 23) + 60)  # bar 24 has not opened: no exit price yet
    assert x.s.trades()[0].state == "open"
    _step(x, float(times[24]) + 1)  # bar 24 opened: its open is the exit
    t = x.s.trades()[0]
    assert (t.state, t.code, t.exit_price) == ("closed", "exit", pytest.approx(124.0))
    assert t.signal_time == int(times[23])
    assert t.exit_time == int(times[24])
    assert t.net == pytest.approx(_net(121.0, 124.0), rel=1e-9)


def test_an_exit_condition_on_the_last_bar_waits_for_the_next_open(setup: Any) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 10, "exit": "rule_false"})
    x.s.fired([(_fired(alert, times, 20), alert)])
    flags = np.zeros(len(times), dtype=np.bool_)
    flags[22] = True
    x.s.exits(alert.id, "AAPL", times[:23], {"long": flags[:23]})
    x.clock[0] = _closes(times, 22) + 60
    x.bars.clock[0] = float(times[23]) - 1  # bar 23 has not opened
    x.s.step(x.clock[0], time.monotonic() + 30, True)
    assert x.s.trades()[0].state == "open"


def test_check_ins_and_the_exit_are_lines_without_buy_or_sell(setup: Any) -> None:
    x, times = setup, setup.times
    x.box[0] = _settings(follow_up={"check_ins": ["1h", "1d"]})
    alert = _watcher({"horizon": 3, "stop": {"kind": "percent", "value": 10}})
    x.s.fired([(_fired(alert, times, 20), alert)])
    (t,) = x.s.trades()
    assert [c.delay for c in t.check_ins] == ["1h", "1d"]
    _, opens, closes = nyse_hours()
    k = int(np.searchsorted(opens, _closes(times, 20)))
    assert t.check_ins[0].due == opens[k] + 3600  # an hour into the next session
    assert t.check_ins[1].due == closes[k]  # the next session's close
    _step(x, float(opens[k]) + 3600)
    _step(x, float(closes[k]) + 60)
    _step(x, _closes(times, 23) + 60)
    keys = [line[0] for line in x.sent]
    trade = x.s.trades()[0].id
    assert keys == [f"follow:{trade}:1h", f"follow:{trade}:1d", f"follow:{trade}:exit"]
    text = "\n".join(line[2] for line in x.sent)
    assert "buy" not in text.lower()
    assert "sell" not in text.lower()
    assert x.sent[0][2].startswith("AAPL, Moving averages lined up, fired ")
    assert "entry 121.00; now 121.50, +0.41% gross" in x.sent[0][2]
    assert "a unit)" in x.sent[0][2]
    assert "stop not hit" in x.sent[0][2]
    assert "SPY +0.41% over the same time" in x.sent[1][2]
    assert "closed at the horizon's close 123.50" in x.sent[2][2]
    assert "+1.92% net, +0.19 R" in x.sent[2][2]  # the stop gives R


def test_a_line_says_the_short_names_and_links_the_ticker(setup: Any) -> None:
    """FL1 (ADR 0245): ^GSPC reads SPX, as on the screens; a symbol gone from the universe while
    its trade is open, its ticker."""
    x, times = setup, setup.times
    x.box[0] = _settings(follow_up={"check_ins": ["1d", "2d"]})
    for symbol, name in (("AAPL", "SPX"), ("SPY", "BTC")):
        x.bars.infos[symbol] = US.model_copy(update={"symbol": symbol, "display": name})
    alert = _watcher({"horizon": 10})
    x.s.fired([(_fired(alert, times, 20), alert)])
    _step(x, _closes(times, 21) + 60)
    del x.bars.infos["AAPL"]
    _step(x, _closes(times, 22) + 60)
    known, gone = (line[2] for line in x.sent)
    assert known.startswith("SPX, Moving averages lined up, fired ")
    assert "; BTC +0.41% over the same time" in known
    assert gone.startswith("AAPL, Moving averages lined up, fired ")
    assert [line[3] for line in x.sent] == ["AAPL", "AAPL"]


def test_a_muted_row_sends_no_check_in_or_exit_but_is_still_followed(setup: Any) -> None:
    """NT8's answer: Mute silences the row's Telegram, the follow-up's lines too."""
    x, times = setup, setup.times
    x.box[0] = _settings(follow_up={"check_ins": ["1d"]})
    alert = _watcher({"horizon": 3})
    x.s.fired([(_fired(alert, times, 20), alert)])
    for at in (_closes(times, 21) + 60, _closes(times, 23) + 60):
        x.clock[0] = at
        assert x.s.step(at, time.monotonic() + 30, True, muted={("w1", "AAPL")})
    (t,) = x.s.trades()
    assert x.sent == []
    assert [k[0] for k in x.kept] == [f"follow:{t.id}:1d", f"follow:{t.id}:exit"]  # UT4: kept
    assert t.state == "closed"  # still played, and shown in Follow-ups
    assert all(c.sent for c in t.check_ins)  # unmuting later sends no backlog


def test_the_money_switch_off_leaves_the_amount_out(setup: Any) -> None:
    x, times = setup, setup.times
    x.box[0] = _settings(money=False, follow_up={"check_ins": []})
    alert = _watcher({"horizon": 1})
    x.s.fired([(_fired(alert, times, 20), alert)])
    _step(x, _closes(times, 21) + 60)
    assert len(x.sent) == 1
    assert "a unit" not in x.sent[0][2]


def test_overdue_check_ins_send_one_line(setup: Any) -> None:
    x, times = setup, setup.times
    x.box[0] = _settings(follow_up={"check_ins": ["1h", "1d"]})
    alert = _watcher({"horizon": 10})
    x.s.fired([(_fired(alert, times, 20), alert)])
    _step(x, _closes(times, 22) + 60)  # both due by now: one line, the newest's
    trade = x.s.trades()[0]
    assert [line[0] for line in x.sent] == [f"follow:{trade.id}:1d"]
    assert all(c.sent for c in trade.check_ins)


def test_a_research_trade_sends_only_its_exit(setup: Any, tmp_path: Path) -> None:
    x, times = setup, setup.times
    x.box[0] = _settings(follow_up={"check_ins": ["1h"]})
    frame = _frame(times)
    feed = ResearchFeed(lambda: True, lambda _: [US], lambda _i, _n: frame, lambda _: US)
    service = FollowUpService(
        FollowUps(tmp_path / "r.db"),
        x.bars,
        settings=lambda: x.box[0],
        research=feed,
        send=x.sent.extend,
        clock=lambda: x.clock[0],
    )
    alert = _watcher({"horizon": 2}, research=True)
    service.fired([(_fired(alert, times, 20), alert)])
    for i in (21, 22):
        x.clock[0] = _closes(times, i) + 60
        service.step(x.clock[0], time.monotonic() + 30, True)
    (t,) = service.trades()
    service.close()
    assert t.research
    assert t.state == "closed"
    assert [line[0] for line in x.sent] == [f"follow:{t.id}:exit"]


def test_a_firing_while_open_is_counted_not_traded(setup: Any) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 10})
    x.s.fired([(_fired(alert, times, 20), alert)])
    _step(x, _closes(times, 21) + 60)
    x.s.fired([(_fired(alert, times, 21, seq=2), alert)])
    (t,) = x.s.trades()
    assert t.fired_while_open == 1
    _step(x, _closes(times, 22) + 60)  # a step after keeps the count
    assert x.s.trades()[0].fired_while_open == 1


def test_one_symbols_fault_is_a_note_and_the_others_play(setup: Any) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 10})
    x.bars.infos["BAD"] = US.model_copy(update={"symbol": "BAD"})
    x.s.fired(
        [
            (_fired(alert, times, 20, symbol="BAD"), alert),
            (_fired(alert, times, 20, seq=2), alert),
        ]
    )
    _step(x, _closes(times, 21) + 60)
    got = {t.symbol: t for t in x.s.trades()}
    assert got["BAD"].state == "waiting"
    assert "no bars" in (got["BAD"].note or "")
    assert got["AAPL"].state == "open"


def test_a_deleted_alerts_trades_go_with_it(setup: Any) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 10})
    x.s.fired([(_fired(alert, times, 20), alert)])
    x.s.delete_alert(alert.id)
    _step(x, _closes(times, 21) + 60)
    assert x.s.trades() == []
    assert not x.s.has_live()


def test_a_decision_linked_meanwhile_is_kept(setup: Any) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 10})
    x.s.fired([(_fired(alert, times, 20), alert)])
    trade = x.s.trades()[0].id
    x.s.link(trade, "d1")
    _step(x, _closes(times, 21) + 60)
    assert x.s.trades()[0].decision_id == "d1"


def test_a_watcher_off_takes_no_trade_and_a_price_alert_needs_a_plan(setup: Any) -> None:
    x, times = setup, setup.times
    off = _watcher({"on": False})
    x.s.fired([(_fired(off, times, 20), off)])
    price = Alert.model_validate(
        {
            "symbol": "AAPL",
            "title": "AAPL above 150",
            "rule": {"kind": "price", "direction": "crossing_up", "level": 150},
            "id": "p1",
            "created_at": 0.0,
        }
    )
    fired = Fired(seq=3, alert_id="p1", symbol="AAPL", title="t", time=1.0, price=150.0)
    x.s.fired([(fired, price)])
    assert x.s.trades() == []


def test_a_thousand_open_trades_on_1m_bars_fit_nt2s_budget(budget: Budget, tmp_path: Path) -> None:
    """NT2's five seconds a check: 1,000 open shadow trades on 1m bars (100 symbols, ten each,
    two sessions of bars each) played in one step."""
    _, opens, closes = nyse_hours()
    k = int(np.searchsorted(opens, date_to_ts(date(2026, 12, 1))))
    minutes = np.concatenate(
        [np.arange(opens[i], closes[i], 60, dtype=np.int64) for i in (k, k + 1)]
    )
    rng = np.random.default_rng(0)
    frames: dict[tuple[str, Interval], BarFrame] = {}
    for n in range(100):
        walk = 100 * np.exp(np.cumsum(rng.normal(0, 1e-3, len(minutes))))
        frames[(f"S{n}", Interval.MIN1)] = BarFrame.from_columns(
            minutes, walk, walk * 1.001, walk * 0.999, walk
        )
    frames[("SPY", Interval.MIN1)] = frames[("S0", Interval.MIN1)]
    clock = [float(closes[k + 1]) + 60]
    bars = FakeBars(frames, clock)
    service = FollowUpService(
        FollowUps(tmp_path / "t.db"),
        bars,  # pyright: ignore[reportArgumentType]
        settings=lambda: _settings(follow_up={"check_ins": []}),
        clock=lambda: clock[0],
    )
    plan = {
        "horizon": 1000,
        "stop": {"kind": "atr", "value": 500},
        "target": {"kind": "percent", "value": 50},
    }
    alert = _watcher(plan, interval="1m")
    rang = [
        (
            Fired(
                seq=10 * n + j,
                alert_id=f"a{j}",
                symbol=f"S{n}",
                title="t",
                time=float(minutes[50 + j]) + 60,
                bar=int(minutes[50 + j]),
                kind="watcher",
            ),
            alert.model_copy(update={"id": f"a{j}"}),
        )
        for n in range(100)
        for j in range(10)
    ]
    service.fired(rang)
    service.step(clock[0], time.monotonic() + 60, True)  # the entries
    trades = service.trades()
    assert len(trades) == 1000
    assert all(t.state == "open" for t in trades)
    began = time.monotonic()
    assert service.step(clock[0], time.monotonic() + 60, True)
    took = time.monotonic() - began
    played = service.trades()
    service.close()
    budget(took, 5.0)
    assert all(math.isfinite(t.net or math.nan) for t in played)


def test_a_horizon_in_sessions_stays_open_until_its_last_session_closes(setup: Any) -> None:
    x, times = setup, setup.times
    alert = _watcher({"horizon": 5, "by_days": True})
    x.s.fired([(_fired(alert, times, 20), alert)])
    _step(x, _closes(times, 22) + 60)  # the entry's session and the next: 3 more to go
    assert x.s.trades()[0].state == "open"
    _step(x, _closes(times, 25) + 60)  # the 5th session counting the entry's has closed
    t = x.s.trades()[0]
    assert (t.state, t.code, t.exit_time) == ("closed", "neither", int(times[25]))


class OneTick:
    """The live feed's newest trade of a symbol."""

    def __init__(self, tick: Any) -> None:
        self.tick = tick

    def since(self, _seq: int, _symbols: list[str]) -> tuple[int, list[Any]]:
        return 1, [self.tick]


@pytest.mark.parametrize(
    ("fired", "traded", "regular"),
    [(-3600.0, -3540.0, False), (30.0, 75.0, True)],  # pre-market; in a minute the bars lack
    ids=["pre-market", "a minute missing"],
)
def test_a_price_alerts_entry_falls_back_to_the_next_bars_open(
    tmp_path: Path, fired: float, traded: float, regular: bool
) -> None:
    _, opens, _ = nyse_hours()
    k = int(np.searchsorted(opens, date_to_ts(date(2026, 12, 1))))
    minutes = np.arange(opens[k], opens[k] + 30 * 60, 60, dtype=np.int64)
    minutes = np.delete(minutes, 1)  # the second minute has no bar
    fired_at = float(opens[k]) + fired
    clock = [float(opens[k]) + traded + 1]  # the trade came; no bar after the firing yet
    one = _frame(minutes)
    bars = FakeBars({("AAPL", Interval.MIN1): one, ("SPY", Interval.MIN1): one}, clock)
    tick = Tick("AAPL", float(opens[k]) + traded, 99.0, regular, "")
    service = FollowUpService(
        FollowUps(tmp_path / "app.db"),
        bars,  # pyright: ignore[reportArgumentType]
        live=OneTick(tick),  # pyright: ignore[reportArgumentType]
        clock=lambda: clock[0],
    )
    price = Alert.model_validate(
        {
            "symbol": "AAPL",
            "title": "AAPL above 150",
            "rule": {"kind": "price", "direction": "crossing_up", "level": 150},
            "id": "p1",
            "created_at": 0.0,
            "follow_up": {"horizon": 100},
        }
    )
    service.fired([(Fired(seq=1, alert_id="p1", symbol="AAPL", title="t", time=fired_at,
                          price=150.0), price)])  # fmt: skip
    assert service.step(clock[0], time.monotonic() + 30, True)
    assert service.trades()[0].state == "waiting"
    clock[0] = float(opens[k]) + 20 * 60
    for _ in range(2):
        assert service.step(clock[0], time.monotonic() + 30, True)
    (t,) = service.trades()
    service.close()
    i = int(np.searchsorted(minutes, fired_at, side="right"))
    assert t.note is None
    assert (t.state, t.entry_time, t.entry) == ("open", int(minutes[i]), 100.0 + i)


def test_each_trade_measures_the_benchmark_over_its_own_window(tmp_path: Path) -> None:
    times = _days(40)
    clock = [_closes(times, 32) + 60]
    spy = _frame(times, [200.0 + 2 * i for i in range(40)])
    frames = {("AAPL", Interval.D1): _frame(times), ("MSFT", Interval.D1): _frame(times)}
    bars = FakeBars({**frames, ("SPY", Interval.D1): spy}, clock)
    service = FollowUpService(
        FollowUps(tmp_path / "app.db"),
        bars,  # pyright: ignore[reportArgumentType]
        settings=lambda: _settings(follow_up={"check_ins": []}),
        clock=lambda: clock[0],
    )
    late, early = _watcher({"horizon": 50}), _watcher({"horizon": 50})
    service.fired([(_fired(late, times, 30), late)])  # played first: SPY read from bar 31 on
    service.fired([(_fired(early, times, 10, seq=2, symbol="MSFT"), early)])
    assert service.step(clock[0], time.monotonic() + 30, True)
    by = {t.symbol: t for t in service.trades()}
    service.close()
    assert by["MSFT"].bench_return == pytest.approx(spy.close[32] / spy.open[11] - 1, rel=1e-12)
    assert by["AAPL"].bench_return == pytest.approx(spy.close[32] / spy.open[31] - 1, rel=1e-12)


def test_a_deleted_alerts_exit_condition_is_dropped(setup: Any) -> None:
    x, times = setup, setup.times
    x.s.exits("w1", "AAPL", times, {"long": np.zeros(len(times), dtype=np.bool_)})
    x.s.delete_alert("w1")
    assert x.s._flags == {}


def test_the_records_random_bar_is_kept_until_a_trade_closes(
    setup: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    x, times = setup, setup.times
    x.box[0] = _settings(follow_up={"check_ins": [], "minimum": 2})
    alert = _watcher({"horizon": 2})
    for seq, k in enumerate((5, 10)):
        x.s.fired([(_fired(alert, times, k, seq=seq), alert)])
        _step(x, _closes(times, k + 3) + 60)
    reads: list[int] = []
    real = x.s._read

    def read(*a: Any) -> Any:
        reads.append(1)
        return real(*a)

    monkeypatch.setattr(x.s, "_read", read)
    (first,) = x.s.records()
    (again,) = x.s.records()
    assert first.random_n > 0
    assert (again.random, again.random_n) == (first.random, first.random_n)
    assert len(reads) == 1
    x.s.fired([(_fired(alert, times, 20, seq=3), alert)])
    _step(x, _closes(times, 23) + 60)
    reads.clear()
    x.s.records()
    assert len(reads) == 1  # a new closed trade: drawn again
