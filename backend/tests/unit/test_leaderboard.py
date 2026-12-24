"""The leaderboard's walk (B7a): the holdout date, the calendar windows, who takes part, the joint
choice by the median, the stitching, the families' grids; the API's rows (deflated, ranked)."""

from __future__ import annotations

import itertools
from datetime import date
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.analysis.synthetic import Scenario, synthetic_bars
from app.api import leaderboard as api
from app.api import trials as tr
from app.backtest import leaderboard as lb
from app.backtest import sizing
from app.backtest.engine import Settings, Trade
from app.backtest.evaluation import Moments
from app.backtest.families import FAMILIES, SIDES, families_of, side_of, variant
from app.backtest.market import YEAR_SECONDS
from app.backtest.metrics import Metrics
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.signals import IndicatorSource
from app.backtest.strategy import RulesStrategy
from app.data.resample import resample
from app.models.bars import BarFrame, Interval
from app.models.symbols import SymbolInfo

DAY = 86_400
POSITION = PROFILES[ProfileId.POSITION]
SETTINGS = Settings(capital=100_000, cost=0.0005, decide_after=5, reversal_window=20)


def info(symbol: str) -> SymbolInfo:
    return SymbolInfo(
        symbol=symbol, display=symbol, name=symbol, type="index", group="T", exchange="NYSE"
    )


def listing(symbol: str, frame: BarFrame) -> lb.Listing:
    source = IndicatorSource(
        frame, Interval.D1, lambda iv: resample(frame, iv), POSITION.context_intervals, info(symbol)
    )
    return lb.Listing(info(symbol), source)


def daily(days: int, first_day: int = 0) -> BarFrame:
    close = 100 + np.arange(days, dtype=np.float64) * 0.01
    return BarFrame.from_columns(
        time=[(first_day + k) * DAY for k in range(days)],
        open=close,
        high=close + 0.5,
        low=close - 0.5,
        close=close,
    )


def test_the_holdout_starts_at_70_percent_of_the_whole_span() -> None:
    a, b = listing("A", daily(100, first_day=0)), listing("B", daily(51, first_day=50))
    # From day 0 (A's first) to day 100 (B's last): 0.7 x 100 days.
    assert lb.holdout_start([a, b]) == 70 * DAY
    # 0.7 x 99 days is day 69.3: down to its midnight (V1a-7).
    assert lb.holdout_start([listing("A", daily(100))]) == 69 * DAY


def test_windows_follow_each_other_up_to_the_holdout() -> None:
    # A year is 365.25 days: every boundary goes down to its midnight (V1a-7).
    end = round(4.5 * YEAR_SECONDS)
    assert lb.windows(0, end, inside=2, outside=1) == [
        (0, 730 * DAY, 1095 * DAY),
        (365 * DAY, 1095 * DAY, 1461 * DAY),
        (730 * DAY, 1461 * DAY, end),  # the last stops at the holdout
    ]
    assert lb.windows(0, 730 * DAY, inside=2, outside=1) == []  # no room after the first span


def test_intraday_windows_begin_between_two_sessions() -> None:
    """V1a-7: from a first 5m bar at 14:30 UTC, a raw calendar boundary falls inside a session."""
    first = 52_200
    end = lb.midnight(first + round(3.5 * YEAR_SECONDS))  # a holdout, as holdout_start gives it
    spans = lb.windows(first, end, inside=1, outside=0.5)
    assert len(spans) == 5
    assert all(t % DAY == 0 for span in spans for t in span)
    assert all(a[2] == b[1] for a, b in itertools.pairwise(spans))


def test_runs_start_on_a_sessions_first_bar_when_sessions_span_midnight(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """V1a-7: hourly bars whose sessions open at 18:00 UTC (futures, FX): midnight UTC is inside a
    session, so every in-sample, out-of-sample and holdout run starts on a session's first bar."""
    hour = 3_600
    times = np.arange(18 * hour, int(1.5 * YEAR_SECONDS), hour, dtype=np.int64)  # from an opening
    close = 100 + np.arange(len(times), dtype=np.float64) * 0.001
    frame = BarFrame.from_columns(
        time=times, open=close, high=close + 0.5, low=close - 0.5, close=close
    ).with_session((times + 6 * hour) // DAY)
    starts: list[int] = []

    def record(frame: BarFrame, interval: Any, profile: Any, x: SymbolInfo, signals: Any,
               strategy: Any, settings: Settings, start: int) -> Any:  # fmt: skip
        starts.append(int(frame.time[start]))
        bars = len(frame) - start
        result = SimpleNamespace(
            equity=np.full(bars, settings.capital),
            in_market=np.zeros(bars, bool),
            trades=[],
            idle=None,
        )
        return SimpleNamespace(metrics=SimpleNamespace(sharpe=0.5), result=result)

    monkeypatch.setattr(lb, "trade", record)
    listings = [listing("ES", frame)]
    holdout = lb.holdout_start(listings)
    points = _points([2])
    lb.walk(points, listings, POSITION, Interval.H1, SETTINGS, holdout, 0.25, 1 / 12, key=str)
    lb.on_holdout(points[0][1], listings, POSITION, Interval.H1, SETTINGS, holdout)
    assert len(starts) > 2
    assert all((t + 6 * hour) % DAY == 0 for t in starts)


def test_too_many_windows_are_refused() -> None:
    end = lb.midnight(round(201 * YEAR_SECONDS))
    assert len(lb.windows(0, end, inside=1, outside=1)) == lb.MAX_WINDOWS
    with pytest.raises(ValueError, match="More than"):
        lb.windows(0, end + 1, inside=1, outside=1)  # one more


def _fake_trade(table: dict[tuple[str, int], float]) -> Any:
    """``trade`` replaced: an in-sample run's Sharpe from ``table`` ((symbol, point's length):
    Sharpe); an out-of-sample run gains 1 % a bar for the point of length 2, 0 otherwise."""

    def fake(frame: BarFrame, interval: Any, profile: Any, x: SymbolInfo, signals: Any,
             strategy: Any, settings: Settings, start: int) -> Any:  # fmt: skip
        length = strategy.indicators[0].params["length"]
        bars = len(frame) - start
        growth = 1.01 if length == 2 else 1.0
        equity = settings.capital * growth ** np.arange(1, bars + 1)
        result = SimpleNamespace(equity=equity, in_market=np.ones(bars, bool), trades=[], idle=None)
        sharpe = table.get((x.symbol, length))
        return SimpleNamespace(metrics=SimpleNamespace(sharpe=sharpe), result=result)

    return fake


def _points(lengths: list[int]) -> list[lb.Point]:
    family = families_of(ProfileId.LONG_TERM)[0]  # the weekly trend: one SMA length
    base = variant(family.strategy, "long").model_copy(update={"profile": ProfileId.POSITION})
    out: list[lb.Point] = []
    for n in lengths:
        s = base.model_copy(deep=True)
        s.indicators[0].params["length"] = n
        out.append(([float(n)], s))
    return out


def test_the_point_with_the_best_median_is_chosen_for_every_symbol(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Point 2 is best on B and C (median 1.0), point 3 best on A only (median 0.5).
    table = {
        ("A", 2): 0.1,
        ("B", 2): 1.0,
        ("C", 2): 2.0,
        ("A", 3): 5.0,
        ("B", 3): 0.5,
        ("C", 3): 0.0,
    }
    monkeypatch.setattr(lb, "trade", _fake_trade(table))
    days = round(3.2 * 365.25)
    listings = [listing(s, daily(days)) for s in "ABC"]
    holdout = int(listings[0].frame.time[-1]) + DAY
    walked = lb.walk(
        _points([3, 2]), listings, POSITION, Interval.D1, SETTINGS, holdout, 2, 1, key=str
    )
    assert [c.values for c in walked.windows] == [[2.0], [2.0]]
    assert [c.symbols for c in walked.windows] == [3, 3]
    assert walked.values == [2.0]
    for run in walked.runs:
        assert run.metrics is not None
        assert len(run.sharpes) == 2 * 2  # two points in each of two windows
        # Stitched: 1 % a bar over every out-of-sample bar, the second window from the first's end.
        assert run.equity is not None
        times = listings[0].frame.time
        oos = int(np.searchsorted(times, holdout)) - int(
            np.searchsorted(times, lb.midnight(int(times[0]) + round(2 * YEAR_SECONDS)))
        )
        assert len(run.equity) == oos
        assert run.equity[-1] == pytest.approx(SETTINGS.capital * 1.01**oos, rel=1e-9)


def test_a_young_symbol_joins_once_its_history_covers_the_in_sample(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lb, "trade", _fake_trade({}))
    days = round(4.2 * 365.25)
    old = listing("A", daily(days))
    young = listing("B", daily(days - 400, first_day=400))  # starts 400 days later
    holdout = int(old.frame.time[-1]) + DAY
    walked = lb.walk(
        _points([2]), [old, young], POSITION, Interval.D1, SETTINGS, holdout, 2, 1, key=str
    )
    # B (from day 400) misses the windows whose in-sample starts on day 0 and 365: joins the third.
    assert [c.symbols for c in walked.windows] == [1, 1, 2]
    first_b = walked.runs[1].first
    assert first_b is not None
    assert walked.runs[0].first is not None
    assert first_b > walked.runs[0].first
    too_young = listing("C", daily(200, first_day=days - 200))
    alone = lb.walk(
        _points([2]), [old, too_young], POSITION, Interval.D1, SETTINGS, holdout, 2, 1, key=str
    )
    assert alone.runs[1].metrics is None  # it never takes part: too short


def test_a_gap_in_a_joined_symbols_bars_stays_flat(monkeypatch: pytest.MonkeyPatch) -> None:
    # A has no bar from day 730 to 1114: the window whose in-sample year is [730, 1096) leaves it
    # out, though its out-of-sample year has bars of A, which stay flat there.
    monkeypatch.setattr(lb, "trade", _fake_trade({}))
    days = [d for d in range(round(6.2 * 365.25)) if not 730 <= d < 1115]
    close = np.full(len(days), 100.0)
    gap = BarFrame.from_columns(
        time=[d * DAY for d in days], open=close, high=close + 1, low=close - 1, close=close
    )
    full = daily(round(6.2 * 365.25))
    holdout = int(full.time[-1]) + DAY
    walked = lb.walk(
        _points([2]), [listing("A", gap), listing("B", full)], POSITION, Interval.D1, SETTINGS,
        holdout, 1, 1, key=str,
    )  # fmt: skip
    a = walked.runs[0]
    assert a.equity is not None
    first = int(np.searchsorted(gap.time, lb.midnight(int(gap.time[0]) + round(YEAR_SECONDS))))
    assert len(a.equity) == len(gap) - first  # every bar from its first out-of-sample one
    # A sat out two windows: one with no out-of-sample bar of it, one with no in-sample bar.
    assert [c.symbols for c in walked.windows].count(1) == 2


def test_stop_is_checked_after_each_window(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lb, "trade", _fake_trade({}))
    days = round(5.2 * 365.25)
    calls: list[int] = []

    def tick() -> bool:
        calls.append(1)
        return len(calls) == 2

    with pytest.raises(lb.Stopped):
        lb.walk(
            _points([2]),
            [listing("A", daily(days))],
            POSITION,
            Interval.D1,
            SETTINGS,
            days * DAY,
            2,
            1,
            key=str,
            tick=tick,
        )
    assert len(calls) == 2


def five_minute(sessions: int) -> BarFrame:
    """``sessions`` weekdays of regular-hours 5m bars (78 a session) from 2018-01-01."""
    days = np.busday_offset(np.datetime64("2018-01-01"), np.arange(sessions), roll="forward")
    day = days.astype(np.int64)
    time = (day[:, None] * DAY + 52_200 + np.arange(78)[None, :] * 300).ravel()  # 14:30 UTC on
    close = 100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.001, time.size)))
    frame = BarFrame.from_columns(
        time=time, open=close, high=close * 1.001, low=close * 0.999, close=close
    )
    return frame.with_session(np.repeat(day, 78))


def test_a_long_intraday_history_is_loaded_whole_and_cut_before_each_span(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """V1a-1: the leaderboard loads every cached bar (up to ``HISTORY_LIMIT``, not the newest
    20,000), and a history longer than ``LONG`` trades from ``WARM`` bars before each span."""
    from app.data.bar_service import _window  # noqa: PLC0415  # pyright: ignore[reportPrivateUsage] - the service's real cut

    full = five_minute(400)  # 31,200 bars: over the old limit of 20,000
    days = full.session
    assert days is not None
    x = SymbolInfo(symbol="X", display="X", name="X", type="stock", group="T", exchange="NYSE")

    class Service:
        def get_bars(self, symbol: str, interval: Interval, **kw: Any) -> Any:
            frame, _ = _window(full, days, None, None, kw["limit"], None)
            return SimpleNamespace(frame=frame, symbol=x)

    service: Any = Service()
    listings, skipped = api.listings_of(ProfileId.DAY, ["X"], date(2026, 1, 1), service)
    assert skipped == {}
    assert len(listings[0].frame) == len(full)

    runs: list[tuple[int, int]] = []

    def record(frame: BarFrame, interval: Any, profile: Any, info_: SymbolInfo, signals: Any,
               strategy: Any, settings: Settings, start: int) -> Any:  # fmt: skip
        runs.append((int(frame.time[0]), start))
        bars = len(frame) - start
        result = SimpleNamespace(
            equity=np.full(bars, settings.capital), in_market=np.zeros(bars, bool), trades=[]
        )
        return SimpleNamespace(metrics=SimpleNamespace(sharpe=0.5), result=result)

    monkeypatch.setattr(lb, "trade", record)
    family = families_of(ProfileId.DAY)[0]
    points = list(family.points("long"))[:1]
    day = PROFILES[ProfileId.DAY]
    holdout = lb.holdout_start(listings)
    lb.walk(points, listings, day, Interval.MIN5, SETTINGS, holdout, 0.25, 1 / 12, key=str)
    times = full.time
    assert runs
    for first, start in runs:
        assert start == min(  # never built on more than WARM bars before its span
            int(np.searchsorted(times, first)) + start, lb.WARM
        )
    assert any(first > times[0] for first, _ in runs)  # the cut applied


def test_a_close_at_a_windows_end_is_not_counted_among_the_trades(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """V1a-4: each out-of-sample window closes one trade by a stop and the one still open at its
    end; only the stops count toward ``MIN_TRADES`` (the row's ``trades``)."""

    def fake(frame: BarFrame, interval: Any, profile: Any, x: SymbolInfo, signals: Any,
             strategy: Any, settings: Settings, start: int) -> Any:  # fmt: skip
        bars = len(frame) - start
        last = len(frame) - 1
        trades = [
            Trade(1, start, 100.0, start + 1, 99.0, "stop", 1, -10.0, -0.01, None, 0.0, 0.0),
            Trade(1, start + 2, 100.0, last, 101.0, "end", 1, 10.0, 0.01, None, 0.0, 0.0),
        ]
        result = SimpleNamespace(
            equity=np.full(bars, settings.capital),
            in_market=np.ones(bars, bool),
            trades=trades,
            idle=None,
        )
        return SimpleNamespace(metrics=SimpleNamespace(sharpe=0.5), result=result)

    monkeypatch.setattr(lb, "trade", fake)
    days = round(4.2 * 365.25)
    listings = [listing(s, daily(days)) for s in "AB"]
    holdout = int(listings[0].frame.time[-1]) + DAY
    walked = lb.walk(
        _points([2]), listings, POSITION, Interval.D1, SETTINGS, holdout, 2, 1, key=str
    )
    windows = len(walked.windows)
    assert windows == 3
    assert [r.metrics.trades for r in walked.runs if r.metrics] == [2 * windows] * 2
    row = api.row_of(families_of(ProfileId.POSITION)[0], "long", walked, SETTINGS.capital)
    assert row.trades == 2 * windows  # the stops of both symbols, not the closes at the ends
    assert [s.trades for s in row.symbols] == [windows] * 2  # the detail adds up to the row


def test_each_windows_forecast_is_computed_once_over_many_symbols(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 9 volatility-sized symbols, more than the cache once held (8): with the points outer and the
    # symbols inner, every point recomputed every symbol's HAR forecast (V1a-5).
    computed: list[BarFrame] = []  # the frames themselves, so no id is reused
    features = sizing.har_features

    def counted(frame: BarFrame, h: int) -> Any:
        computed.append(frame)
        return features(frame, h)

    monkeypatch.setattr(sizing, "har_features", counted)
    sizing.har_volatility.cache_clear()
    family = next(f for f in FAMILIES if f.strategy.sizing.kind == "volatility")
    points = list(family.points("long"))[:3]
    listings = [listing(f"S{k}", synthetic_bars(Scenario.RANDOM_WALK, k, 800)) for k in range(9)]
    holdout = int(listings[0].frame.time[-1]) + DAY
    lb.walk(points, listings, POSITION, Interval.D1, SETTINGS, holdout, 1.0, 1.0, key=str)
    sizing.har_volatility.cache_clear()
    assert len(computed) > 9  # two windows at least
    assert len({id(f) for f in computed}) == len(computed)


def test_the_holdout_run_starts_at_the_holdout_and_trades_only_after_it() -> None:
    frame = synthetic_bars(Scenario.REVERSAL, 1, 1500)
    x = listing("A", frame)
    holdout = int(frame.time[1000])
    model = variant(FAMILIES[0].strategy, "both")
    held = lb.on_holdout(model, [x], POSITION, Interval.D1, SETTINGS, holdout)
    assert len(held) == 1
    late = lb.on_holdout(model, [x], POSITION, Interval.D1, SETTINGS, int(frame.time[-1]))
    assert late == []  # one bar: nothing to trade


def test_every_family_point_is_a_valid_strategy_of_its_profile() -> None:
    for family in FAMILIES:
        for side in SIDES:
            points = list(family.points(side))
            # Short only, a forecast's thresholds are its long side's: one point of them; the
            # residual family's short side mirrors the long's, so its axes still move (QB-D15).
            drops = {"long": "short", "short": "long"}.get(side)
            moves = [a for a in family.axes if a.moves(drops)]
            assert len(points) == np.prod([len(a.values) for a in moves])
            assert len(points) <= 100
            assert len({s.model_dump_json() for _, s in points}) == len(points)  # no repeat
            for values, strategy in points:
                assert strategy.profile == family.profile
                assert side_of(strategy) == side
                assert len(values) == len(family.axes)


def test_a_write_on_top_of_an_older_revision_is_refused(tmp_path: Any) -> None:
    from app.errors import RevisionConflictError  # noqa: PLC0415
    from app.storage.documents import DocumentStore  # noqa: PLC0415

    store = DocumentStore(tmp_path / "app.db", "leaderboard", api.RowNotFoundError)
    revision = api.write_run(store, ProfileId.POSITION, 0, {"status": "done"})
    api.write_run(store, ProfileId.POSITION, revision, {"status": "running"})
    with pytest.raises(RevisionConflictError):  # a Save that read before the Run wrote
        api.write_run(store, ProfileId.POSITION, revision, {"status": "done"})
    store.close()


def test_symbols_are_upper_case_and_each_once() -> None:
    config = api.LeaderboardConfig.model_validate(
        {**api.DEFAULTS[ProfileId.POSITION].model_dump(), "symbols": ["spy", "SPY ", "qqq"]}
    )
    assert config.symbols == ["SPY", "QQQ"]


# --- The API's rows ------------------------------------------------------------------------------


def metrics(sharpe: float, cagr: float, trades: int, drawdown: float = -0.1) -> Metrics:
    return Metrics(
        net_profit=0.0, total_return=0.0, cagr=cagr, volatility=0.1, sharpe=sharpe, sortino=None,
        max_drawdown=drawdown, max_drawdown_bars=1, calmar=None, trades=trades, win_rate=None,
        profit_factor=None, expectancy=None, avg_r=None, exposure=1.0,
    )  # fmt: skip


def row(family: str, sharpes: list[float], trades: int, hold_cagr: float = 0.05) -> api.RowOut:
    symbols = [
        api.SymbolOut(
            symbol=f"S{k}",
            note=None,
            first=None,
            last=None,
            strategy=metrics(s, s / 10, trades // len(sharpes)),
            buy_and_hold=metrics(0.3, hold_cagr, 1),
            beat=s / 10 > hold_cagr,
            returns=Moments(sharpe=s / 16, skew=0.0, kurtosis=3.0, count=1000),
            bars_per_year=252.0,
        )
        for k, s in enumerate(sharpes)
    ]
    return api.RowOut(
        family=family, side="long", name=family, description="", axes=[], values=[1.0],
        windows=[], symbols=symbols, beat=sum(1 for s in symbols if s.beat),
        scored=len(symbols), trades=trades, worst_drawdown=-0.1,
        median_sharpe=float(np.median(sharpes)), median_return=None, median_hold_return=None,
    )  # fmt: skip


def test_rows_are_deflated_by_the_count_and_ranked() -> None:
    few = tr.Trials(1, 0.0)
    rows = [
        row("weak", [0.5, 0.6, 0.4], 60),
        row("strong", [2.0, 2.5, 1.5], 60),
        row("rare", [3, 3, 3], 10),
    ]
    out = api.ranked([api.deflate(r, lambda _: few) for r in rows])
    assert [r.family for r in out] == ["strong", "weak", "rare"]
    assert [r.rank for r in out] == [1, 2, None]
    assert out[2].note == "Not enough trades: 10 out of sample (30 needed)"
    assert all(s.trials == 1 for r in out for s in r.symbols)
    # Many trials whose Sharpes spread: the same returns deflate to less.
    many = tr.Trials(5000, 4.0)
    strong = api.deflate(rows[1], lambda _: many)
    assert strong.median_dsr is not None
    assert out[0].median_dsr is not None
    assert strong.median_dsr < out[0].median_dsr


def test_ties_are_broken_by_the_median_sharpe() -> None:
    a, b = row("a", [1.0], 40), row("b", [2.0], 40)
    tied = [r.model_copy(update={"median_dsr": 0.0, "note": None}) for r in (a, b)]
    assert [r.family for r in api.ranked(tied)] == ["b", "a"]


def test_a_run_before_roles_needs_most_symbols_out_of_sample_and_on_the_holdout() -> None:
    good = row("g", [2.0, 2.0, 0.1], 60)  # beats on 2 of 3
    assert not api.beats(good, None)  # no holdout yet
    held = api.HoldoutOut(
        first=lb.day_of(0),
        symbols=[],
        beat=0,
        trades=0,
        median_return=None,
        median_hold_return=None,
    )
    one = api.HeldOut(
        symbol="S0", strategy=metrics(1, 0.2, 1), buy_and_hold=metrics(1, 0.1, 1), beat=True
    )
    two = one.model_copy(update={"beat": False})
    assert api.beats(
        good.model_copy(
            update={"holdout": held.model_copy(update={"symbols": [one, one, two], "beat": 2})}
        ),
        None,
    )
    assert not api.beats(
        good.model_copy(
            update={"holdout": held.model_copy(update={"symbols": [one, two], "beat": 1})}
        ),
        None,
    )
    assert not api.beats(row("b", [0.1, 0.1, 2.0], 60).model_copy(update={"holdout": held}), None)


def test_a_role_needs_its_account_to_pass_out_of_sample_and_on_the_holdout() -> None:
    """BT1: the symbols that beat buy-and-hold no longer decide."""
    held = api.HoldoutOut(
        first=lb.day_of(0),
        symbols=[],
        beat=0,
        trades=0,
        median_return=None,
        median_hold_return=None,
    )
    for out, on, good in ((True, True, True), (True, False, False), (False, True, False)):
        r = row("g", [0.1, 0.1, 0.1], 60).model_copy(
            update={"passes": out, "holdout": held.model_copy(update={"passes": on})}
        )
        assert (r.beat, api.beats(r, "beat"), api.beats(r, "risk")) == (0, good, good)
    assert not api.beats(row("n", [2.0], 60).model_copy(update={"passes": True}), "risk")
    assert [api.ending(role, good) for role in ("beat", "risk") for good in (True, False)] == [
        "",
        " (does not beat buy-and-hold)",
        " · cuts risk",
        " (does not cut risk)",
    ]


def test_a_row_that_ran_on_no_symbol_is_not_judged() -> None:
    """Review: it said No, as if its account had failed."""
    config = api.DEFAULTS[ProfileId.POSITION]
    assert config.role == "beat"
    assert api.judged(config, SETTINGS, [], []) == {"account": None, "passes": None}


def test_a_proposed_familys_axes_skip_the_short_side() -> None:
    """The long-only variant drops the short side: a number of it cannot be an axis."""
    ema = {"indicator": 0, "output": "ma"}
    close = {"price": "close"}
    strategy = RulesStrategy.model_validate(
        {
            "profile": "long_term",
            "indicators": [{"id": "ema", "params": {"length": 30}}],
            "long": {"entry": [[{"left": close, "op": "gt", "right": ema}]]},
            "short": {
                "entry": [
                    [
                        {"left": close, "op": "lt", "right": ema},
                        {"left": close, "op": "lt", "right": {"value": 50}},
                    ]
                ]
            },
        }
    )
    axes = api.axes_of(strategy)
    assert [a.path for a in axes] == [("indicators", 0, "params", "length")]
