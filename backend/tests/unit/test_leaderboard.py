"""The leaderboard's walk (B7a): the holdout date, the calendar windows, who takes part, the joint
choice by the median, the stitching, the families' grids; the API's rows (deflated, ranked)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.analysis.synthetic import Scenario, synthetic_bars
from app.api import leaderboard as api
from app.api import trials as tr
from app.backtest import leaderboard as lb
from app.backtest.engine import Settings
from app.backtest.evaluation import Moments
from app.backtest.families import FAMILIES, families_of, variant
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


def test_windows_follow_each_other_up_to_the_holdout() -> None:
    year = YEAR_SECONDS
    spans = lb.windows(0, round(4.5 * year), inside=2, outside=1)
    assert spans == [
        (0, round(2 * year), round(3 * year)),
        (round(1 * year), round(3 * year), round(4 * year)),
        (round(2 * year), round(4 * year), round(4.5 * year)),  # the last stops at the holdout
    ]
    assert lb.windows(0, round(2 * year), inside=2, outside=1) == []  # no room after the first span


def test_too_many_windows_are_refused() -> None:
    year = YEAR_SECONDS
    assert len(lb.windows(0, round(201 * year), inside=1, outside=1)) == lb.MAX_WINDOWS
    with pytest.raises(ValueError, match="More than"):
        lb.windows(0, round(201 * year) + 1, inside=1, outside=1)  # one more


def _fake_trade(table: dict[tuple[str, int], float]) -> Any:
    """``trade`` replaced: an in-sample run's Sharpe from ``table`` ((symbol, point's length):
    Sharpe); an out-of-sample run gains 1 % a bar for the point of length 2, 0 otherwise."""

    def fake(frame: BarFrame, interval: Any, profile: Any, x: SymbolInfo, signals: Any,
             strategy: Any, settings: Settings, start: int) -> Any:  # fmt: skip
        length = strategy.indicators[0].params["length"]
        bars = len(frame) - start
        growth = 1.01 if length == 2 else 1.0
        equity = settings.capital * growth ** np.arange(1, bars + 1)
        result = SimpleNamespace(equity=equity, in_market=np.ones(bars, bool), trades=[])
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
            np.searchsorted(times, int(times[0]) + round(2 * YEAR_SECONDS))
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
    first = int(np.searchsorted(gap.time, int(gap.time[0]) + round(YEAR_SECONDS)))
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
        for side in ("long", "both"):
            points = list(family.points(side))
            assert len(points) == np.prod([len(a.values) for a in family.axes])
            assert len(points) <= 100
            for values, strategy in points:
                assert strategy.profile == family.profile
                assert (side == "long") == (not strategy.short.entry)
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


def test_beats_needs_most_symbols_out_of_sample_and_on_the_holdout() -> None:
    good = row("g", [2.0, 2.0, 0.1], 60)  # beats on 2 of 3
    assert not api.beats(good)  # no holdout yet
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
        )
    )
    assert not api.beats(
        good.model_copy(
            update={"holdout": held.model_copy(update={"symbols": [one, two], "beat": 1})}
        )
    )
    assert not api.beats(row("b", [0.1, 0.1, 2.0], 60).model_copy(update={"holdout": held}))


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
