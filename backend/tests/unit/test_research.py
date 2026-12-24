"""Research in depth (C2, ADR 0040): hand vectors for the pure parts, and the luck check
calibrated on random walks (where the real path is just one more shuffle, so its rank is
uniform)."""

from __future__ import annotations

import statistics
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.analysis.synthetic import Scenario, synthetic_bars
from app.api import research as research_api
from app.api.strategies import signals_of
from app.backtest import research as rs
from app.backtest.engine import Settings, Trade
from app.backtest.examples import EXAMPLES
from app.backtest.metrics import Metrics
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import start_of, trade
from app.backtest.signals import IndicatorSource
from app.backtest.strategy import PythonStrategy, RulesStrategy, Sizing
from app.data.resample import resample
from app.data.synthetic_shuffle import shuffled
from app.models.bars import BarFrame, Interval, date_to_ts
from app.models.calc import Calc
from app.models.symbols import SymbolInfo

REPO = Path(__file__).resolve().parents[3]


def _days(*ds: date) -> np.ndarray:
    return np.array([date_to_ts(d) // 86_400 for d in ds], dtype=np.int64)


def _trade(entry: int, ret: float, pnl: float) -> Trade:
    return Trade(
        side=1,
        entry_index=entry,
        entry_price=1.0,
        exit_index=entry + 1,
        exit_price=1.0,
        reason="exit",
        bars=1,
        pnl=pnl,
        ret=ret,
        r_multiple=None,
        mae=0.0,
        mfe=0.0,
    )


RSI = RulesStrategy.model_validate(
    {
        "profile": "position",
        "indicators": [{"id": "rsi", "params": {"length": 14}}],
        "long": {
            "entry": [
                [{"left": {"indicator": 0, "output": "rsi"}, "op": "lt", "right": {"value": 30}}]
            ],
            "exit": [
                [{"left": {"indicator": 0, "output": "rsi"}, "op": "gt", "right": {"value": 0}}]
            ],
        },
        "exits": {"stop": {"kind": "percent", "value": 8}},
    }
)


def test_years_from_the_previous_years_last_close() -> None:
    days = _days(
        date(2020, 12, 30),
        date(2020, 12, 31),
        date(2021, 1, 4),
        date(2021, 12, 31),
        date(2022, 1, 3),
    )
    equity = np.array([100.0, 110, 121, 99, 120])
    hold = np.array([98.0, 100, 105, 120, 108])  # its first fill's cost and first bar's move
    rows = rs.by_year(days, equity, hold, [0, 2, 4], capital=100)
    assert [(r.year, r.trades) for r in rows] == [(2020, 1), (2021, 1), (2022, 1)]
    assert [r.strategy for r in rows] == pytest.approx([0.10, 99 / 110 - 1, 120 / 99 - 1])
    assert [r.buy_and_hold for r in rows] == pytest.approx([0.0, 0.2, -0.1])  # from the capital
    ruined = rs.by_year(days, np.array([100.0, 0, 0, 0, 0]), hold, [], capital=100)
    assert [r.strategy for r in ruined] == [-1.0, None, None]  # nothing left to return on


def test_a_week_counts_in_the_year_it_closes() -> None:
    """V1a-11: a weekly bar starts on its first trading day, a year or month row counts its last."""
    daily = _days(
        date(2020, 12, 28), date(2020, 12, 31),  # Fri 2021-01-01 a holiday: closes in 2020
        date(2021, 1, 4),
        date(2024, 12, 30), date(2025, 1, 3),  # Wed 2025-01-01 a holiday: closes in 2025
        date(2025, 1, 6), date(2025, 1, 7),
    )  # fmt: skip
    weeks = _days(date(2020, 12, 28), date(2021, 1, 4), date(2024, 12, 30), date(2025, 1, 6))
    last = rs.last_days(weeks, daily)
    np.testing.assert_array_equal(
        last, _days(date(2020, 12, 31), date(2021, 1, 4), date(2025, 1, 3), date(2025, 1, 7))
    )
    rows = rs.by_year(last, np.array([110.0, 121, 133.1, 146.41]), np.ones(4), [], capital=100)
    assert [r.year for r in rows] == [2020, 2021, 2025]  # not 2024: that week closed in 2025


def test_months_from_the_previous_months_last_close() -> None:
    days = _days(
        date(2020, 1, 30), date(2020, 1, 31), date(2020, 2, 3), date(2020, 3, 31), date(2020, 4, 1)
    )
    equity = np.array([100.0, 110, 99, 0, 0])
    hold = np.array([101.0, 100, 105, 84, 42])
    rows = rs.by_month(days, equity, hold, capital=100)
    assert [(r.year, r.month) for r in rows] == [(2020, 1), (2020, 2), (2020, 3), (2020, 4)]
    assert [r.strategy for r in rows[:3]] == pytest.approx([0.10, -0.1, -1.0])
    assert rows[3].strategy is None  # nothing left to return on after the ruin
    assert [r.buy_and_hold for r in rows] == pytest.approx([0.0, 0.05, -0.2, -0.5])


def test_the_break_even_cost() -> None:
    assert rs.break_even([0, 0.05, 0.1, 0.2], [0.1, 0.05, -0.05, -0.2]) == pytest.approx(0.075)
    assert rs.break_even([0, 0.05], [-0.01, -0.02]) == 0.0  # not profitable even without costs
    assert rs.break_even([0, 0.05, 0.1], [0.3, 0.2, 0.1]) is None  # profitable at the highest


def test_each_number_moved_once_by_each_step() -> None:
    found = rs.variants(RSI, default_max_trades=10)
    by: dict[str, list[float]] = {}
    for v in found:
        by.setdefault(v.what, []).append(v.value)
    assert by["rsi[0] length"] == [7, 10, 13, 15, 18, 21]  # rounded: 10.5 -> 10, 17.5 -> 18
    assert by["long.entry[0][0] right"] == pytest.approx([15, 22.5, 27, 33, 37.5, 45])
    assert "long.exit[0][0] right" not in by  # 0 has no fraction to move by
    assert by["exits.stop"] == pytest.approx([4, 6, 7.2, 8.8, 10, 12])
    assert by["max_trades"] == [5, 8, 9, 11, 12, 15]
    assert not any("ma_length" in w for w in by)  # switched off by ma_type = none
    # Each variant differs from the strategy in that one number only.
    v = next(x for x in found if x.what == "long.entry[0][0] right" and x.change == 0.1)
    assert isinstance(v.strategy, RulesStrategy)
    changed = v.strategy.model_dump()
    original = RSI.model_dump()
    assert changed["long"]["entry"][0][0]["right"]["value"] == pytest.approx(33)
    changed["long"]["entry"][0][0]["right"]["value"] = 30
    assert changed == original


def test_a_variation_stays_in_the_parameters_range_and_is_tried_once() -> None:
    sma = RulesStrategy.model_validate(
        {
            "profile": "position",
            "indicators": [{"id": "sma", "params": {"length": 2}}],
            "long": {
                "entry": [
                    [
                        {
                            "left": {"price": "close"},
                            "op": "gt",
                            "right": {"indicator": 0, "output": "ma"},
                        }
                    ]
                ]
            },
            "max_trades": 1,
        }
    )
    by: dict[str, list[float]] = {}
    for v in rs.variants(sma, default_max_trades=10):
        by.setdefault(v.what, []).append(v.value)
    assert by["sma[0] length"] == [1, 3]  # 2 * 0.75 = 1.5 -> 2 (the base) and 2.2 -> 2: once each
    assert by["max_trades"] == [2]  # 0.5 -> 1 (the base, the floor), 1.1 -> 1, 1.25 -> 1, 1.5 -> 2


def test_python_parameters_are_moved_too() -> None:
    files = PythonStrategies(REPO / "strategies")
    params = files.load("breakout_weekly_trend").params
    strategy = {"kind": "python", "profile": "position", "module": "breakout_weekly_trend"}
    found = rs.variants(PythonStrategy.model_validate(strategy), 10, params)
    lengths = [v.value for v in found if v.what == "breakout_weekly_trend length"]
    # 55 moved: 27.5 -> 28, 41.25 -> 41, 49.5 -> 50, 60.500000000000007 -> 61 (55 * 1.1 in
    # floating point), 68.75 -> 69, 82.5 -> 82
    assert lengths == [28, 41, 50, 61, 69, 82]


def test_trades_by_the_regime_known_when_entering() -> None:
    regime = np.array([np.nan, 1, 1, 0, -1, -1])
    trades = [_trade(2, 0.1, 10), _trade(4, -0.05, -5), _trade(5, 0.02, 2), _trade(1, 0.3, 30)]
    decided = [1, 3, 4, 0]  # the bar before each fill at the next open
    rows = {r.regime: r for r in rs.by_regime(regime, 1, trades, decided)}
    assert rows["trend"].trades == 1  # entered at 2: decided at 1
    assert rows["random"].trades == 1  # entered at 4: decided at 3
    assert rows["reversion"].trades == 1
    assert rows["unknown"].trades == 1  # decided at 0: the regime's warm-up
    assert rows["trend"].share_of_bars == pytest.approx(0.4)  # bars 1..5: +1, +1, 0, -1, -1
    assert rows["unknown"].share_of_bars == 0
    assert rows["random"].avg_return == pytest.approx(-0.05)
    at_close = {r.regime: r.trades for r in rs.by_regime(regime, 1, trades, [2, 4, 5, 1])}
    assert at_close == {"trend": 2, "reversion": 2, "random": 0}  # filled at their own close


def test_trades_by_the_volatility_tercile_known_when_entering() -> None:
    vol = np.array([np.nan, 1, 2, 3, 4, 5, 6])  # terciles of 1..6: 2.67 and 4.33
    trades = [_trade(2, 0.1, 10), _trade(5, -0.05, -5), _trade(1, 0.3, 30)]
    decided = [1, 6, 0]
    rows = {r.tercile: r for r in rs.by_volatility(vol, 0, trades, decided)}
    assert {k: r.trades for k, r in rows.items()} == {"low": 1, "mid": 0, "high": 1, "unknown": 1}
    assert [rows[k].share_of_bars for k in ("low", "mid", "high", "unknown")] == pytest.approx(
        [2 / 7, 2 / 7, 2 / 7, 1 / 7]
    )
    assert rows["high"].avg_return == pytest.approx(-0.05)
    # From bar 3 the terciles are those of 3..6 (4.0 and 5.0): bar 5's is mid.
    later = {r.tercile: r.trades for r in rs.by_volatility(vol, 3, trades, [5, 6, 3])}
    assert later == {"low": 1, "mid": 1, "high": 1}


def test_luck_counts_ties_half() -> None:
    luck = rs.luck(0.1, [0.0, 0.1, 0.2, 0.05])
    assert luck.better_than == pytest.approx(2.5 / 4)
    assert (luck.copies, luck.block_days) == (4, rs.BLOCK_DAYS)


def _metrics(total: float, cagr: float | None, trades: int) -> Metrics:
    return Metrics(
        net_profit=total * 1e5,
        total_return=total,
        cagr=cagr,
        volatility=None,
        sharpe=None,
        sortino=None,
        max_drawdown=-0.2,
        max_drawdown_bars=10,
        calmar=None,
        trades=trades,
        win_rate=None,
        profit_factor=None,
        expectancy=None,
        avg_r=None,
        exposure=0.5,
    )


def test_the_summary_says_the_numbers_in_the_past_tense() -> None:
    result = rs.ResearchResult(
        symbol="AAPL",
        interval="1D",
        first="2015-01-02",
        last="2024-12-31",
        bars=2500,
        strategy=_metrics(0.5, 0.042, 40),
        buy_and_hold=_metrics(1.0, 0.072, 1),
        years=[
            rs.YearRow(year=2015, strategy=0.1, buy_and_hold=0.05, trades=4),
            rs.YearRow(year=2016, strategy=-0.1, buy_and_hold=0.1, trades=5),
        ],
        costs=[
            rs.CostRow(cost_pct=c, total_return=0.6 - c, cagr=None, trades=40)
            for c in (0, 0.05, 0.1, 0.2)
        ],
        break_even_cost_pct=None,
        variations=[
            rs.VariantRow(
                what="x", base=1, value=v, change=0.1, total_return=v, cagr=None, trades=1
            )
            for v in (0.2, 0.6, 0.7)
        ],
        watchlist=[
            rs.SymbolRow(symbol="SPY", cagr=0.05, buy_and_hold_cagr=0.04, trades=3),
            rs.SymbolRow(symbol="NVDA", note="No cached bars for NVDA"),
        ],
        regimes=[
            rs.RegimeRow(
                regime="trend", trades=1, win_rate=1, avg_return=0.02, pnl=1, share_of_bars=0.3
            )
        ],
        volatility=[
            rs.VolatilityRow(
                tercile="high", trades=2, win_rate=0.5, avg_return=-0.01, pnl=-1, share_of_bars=0.3
            )
        ],
        luck=rs.luck(0.5, [0.1] * 9 + [0.9]),
        luck_note=None,
        summary="",
    )
    text = rs.summary(result, 0.05)
    assert "net annual return 4.20% (50.00% in all) against 7.20% for buy-and-hold" in text
    assert "made money in 1 of 2 calendar years and beat buy-and-hold in 1" in text
    assert "stayed profitable up to 0.20% a fill" in text
    assert "3 variations were tried" in text
    assert "2 did better than this one; their median total return was 60.00%" in text
    assert "beat buy-and-hold on 1 of 1 other symbols (1 skipped: see the table)" in text
    assert "By the regime when entering: trend 1 trade, 2.00% a trade." in text
    assert "terciles of the bars traded) when entering: high 2 trades, \u22121.00% a trade." in text
    assert "the Evaluate section tests the rules walk-forward" in text
    assert "beat 90.00% of 10 shuffled copies of AAPL" in text
    assert "will" not in text.split()  # no promise
    assert "net of 0.05% a fill and the run's other costs:" in rs.summary(result, 0.05, others=True)
    lost = result.model_copy(update={"break_even_cost_pct": 0.0})
    assert "not profitable even without costs." in rs.summary(lost, 0.05)
    # V1a-10: the sweep moves only the commission; slippage and the other costs stay.
    assert "even without commission (the other costs kept)." in rs.summary(lost, 0.05, others=True)
    # BT1: with interest on idle cash the profit counted is the part above it.
    paid = lost.model_copy(update={"calc": Calc(risk_free_pct=2, cash_interest=True)})
    over = "profitable above what idle cash alone earned even without costs."
    assert over in rs.summary(paid, 0.05)


RW = SymbolInfo(symbol="RW", display="RW", name="RW", type="stock", group="G", exchange="NYSE")


def _rank_on_a_random_walk(seed: int, copies: int) -> float:
    """The real run's luck share on a random walk, against its own shuffled copies."""
    info = RW
    profile = PROFILES[ProfileId.POSITION]
    strategy = RulesStrategy.model_validate(
        {
            "profile": "position",
            "indicators": [{"id": "sma", "params": {"length": 20}}],
            "long": {
                "entry": [
                    [
                        {
                            "left": {"price": "close"},
                            "op": "crosses_above",
                            "right": {"indicator": 0, "output": "ma"},
                        }
                    ]
                ],
                "exit": [
                    [
                        {
                            "left": {"price": "close"},
                            "op": "crosses_below",
                            "right": {"indicator": 0, "output": "ma"},
                        }
                    ]
                ],
            },
            "exits": {"on_opposite": False},
        }
    )
    settings = Settings(capital=1e5, cost=0.0005, decide_after=5, reversal_window=20)
    files = PythonStrategies(REPO / "strategies")  # not read: a rules strategy

    def total(daily: BarFrame) -> float:
        source = IndicatorSource(daily, Interval.D1, lambda iv: resample(daily, iv), (), info)
        signals = signals_of(strategy, source, files)
        run = trade(daily, Interval.D1, profile, info, signals, strategy, settings, 0)
        return run.metrics.total_return

    daily = synthetic_bars(Scenario.RANDOM_WALK, seed, 600)
    real = total(daily)
    return rs.luck(
        real, [total(shuffled(daily, rs.BLOCK_DAYS, k)) for k in range(copies)]
    ).better_than


def test_the_luck_check_is_uniform_on_random_walks() -> None:
    """Calibration (a DUT's null test): on a random walk the real order is one more shuffle, so
    the share of copies it beats is uniform on [0, 1]: mean near 1/2, no pile at either end."""
    ranks = [_rank_on_a_random_walk(seed, 19) for seed in range(24)]
    assert 0.35 < statistics.fmean(ranks) < 0.65
    assert sum(r < 0.5 for r in ranks) in range(6, 19)  # a fair coin, 24 throws: 6..18 (p > 0.99)


def test_the_luck_check_shuffles_only_the_days_traded() -> None:
    """V1a-2: a run from the middle of a history meets copies of the days it traded, after the
    real warm-up. A rule always in the market, on a walk that drifts up in those days only, ends
    where its copies end (before: above every copy, which had blocks of the flat years)."""
    info = RW
    base = synthetic_bars(Scenario.RANDOM_WALK, 7, 3000)
    drift = np.ones(3000)
    drift[2000:] = np.exp(0.0015 * np.arange(1, 1001))
    daily = BarFrame.from_columns(
        time=base.time,
        open=base.open * drift,
        high=base.high * drift,
        low=base.low * drift,
        close=base.close * drift,
        volume=base.volume,
    )
    strategy = RulesStrategy.model_validate(
        {
            "profile": "position",
            "indicators": [{"id": "sma", "params": {"length": 5}}],
            "long": {"entry": [[{"left": {"price": "close"}, "op": "gt", "right": {"value": 0}}]]},
            "exits": {"on_opposite": False},
        }
    )
    profile = PROFILES[ProfileId.POSITION]
    files = PythonStrategies(REPO / "strategies")  # not read: a rules strategy
    first_day = datetime.fromtimestamp(int(daily.time[2000]), UTC).date()
    body = research_api.ResearchRequest.model_validate(
        {"symbol": "RW", "strategy": strategy.model_dump(mode="json"), "start": str(first_day)}
    )
    source = IndicatorSource(
        daily, Interval.D1, lambda iv: resample(daily, iv), profile.context_for(Interval.D1), info
    )
    settings = Settings()
    start = start_of(daily, Interval.D1, first_day)
    signals = signals_of(strategy, source, files)
    real = trade(daily, Interval.D1, profile, info, signals, strategy, settings, start)
    ev: Any = SimpleNamespace(
        bars=SimpleNamespace(symbol=info, frame=daily), interval=Interval.D1, profile=profile
    )
    service: Any = SimpleNamespace(get_bars=lambda *_a, **_k: SimpleNamespace(frame=daily))  # pyright: ignore[reportUnknownLambdaType]
    total = real.metrics.total_return
    luck, note = research_api._luck(ev, body, settings, total, service, files)  # pyright: ignore[reportPrivateUsage]
    assert note is None
    assert luck is not None
    assert total > 3  # the drift: over +300 % in the days traded
    assert max(abs(c - total) for c in luck.copy_returns) / (1 + total) < 0.05


def test_the_keys_of_the_stored_trials_did_not_move_with_the_sizings_forecast() -> None:
    """E6 added ``sizing.forecast``. The keys below were computed before it: a configuration
    tried before must still be found, or its rerun would count as a new trial (ADR 0071)."""
    cross = next(s for n, s in EXAMPLES.items() if "MA 20/50" in n)
    assert rs.structure_key(cross) == (
        "8f74e473f7e3cdaf28582f1941d8e4ddf4ad01c2",
        "49a5678b409005f0a54806ee82bda1c02fe98f16",
    )
    sized = Sizing(kind="volatility", value=15, var_cap=2)
    ohlc = cross.model_copy(update={"sizing": sized})
    assert rs.structure_key(ohlc) == (
        "9d5a60883a4da56f741ab74edd21906d6a91f9d8",
        "b3cfaa0345a8ea9a7832c839d8f471d959a12930",
    )
    # The HAR-RV forecast is another set of rules, and another configuration.
    realized = cross.model_copy(update={"sizing": sized.model_copy(update={"forecast": "har_rv"})})
    assert set(rs.structure_key(realized)).isdisjoint(rs.structure_key(ohlc))
