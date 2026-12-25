"""The robustness passport (BT3, ADR 0261): its tests by hand, the replay that is the walk's own
account, the shuffled copies."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.api.leaderboard import shares_of
from app.backtest import leaderboard as lb
from app.backtest import passport as pp
from app.backtest.account import AgainstHolding, account_of
from app.backtest.engine import Settings
from app.backtest.families import Side, families_of
from app.backtest.metrics import Metrics, compute
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.signals import Signals
from app.data.synthetic_shuffle import shuffled_together
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.calc import Calc
from tests.unit.test_leaderboard import POSITION, listing
from tests.unit.test_trend_portfolio import frames, weekdays

MADE = date(2026, 1, 1)
CAPITAL = 100_000.0
COSTS = Settings(
    capital=CAPITAL,
    cost=0.0005,
    slippage=0.0001,
    borrow=0.01,
    decide_after=5,
    reversal_window=20,
    calc=Calc(risk_free_pct=2, cash_interest=True),
)


def daily(sharpe: float, n: int = 1000) -> FloatArray:
    """Returns whose mean over their deviation is ``sharpe`` over 100 days."""
    x = np.random.default_rng(7).normal(size=n)
    return 0.01 * ((x - x.mean()) / x.std(ddof=1) + sharpe / 10)


def replayed(returns: FloatArray, held: FloatArray | None = None) -> pp.Replayed:
    """An account of ``returns`` beside holding (the same, twice as large)."""
    times = weekdays(len(returns))
    held = 2 * returns if held is None else held
    curves = [CAPITAL * np.cumprod(1 + x) for x in (returns, held)]
    years = float(times[-1] - times[0]) / lb.YEAR_SECONDS

    def metrics(equity: FloatArray) -> Metrics:
        always = np.ones(len(equity), dtype=np.bool_)
        return compute(equity, [], always, years, (len(equity) - 1) / years, CAPITAL)

    a = AgainstHolding(
        strategy=metrics(curves[0]),
        buy_and_hold=metrics(curves[1]),
        after_tax=None,
        hold_after_tax=None,
    )
    return pp.Replayed(a, times, curves[0], curves[1], None)


def made(
    replay: Callable[[pp.Change], pp.Replayed | None],
    keep_pct: int = 50,
    axes: tuple[int, ...] = (0,),
    judge: Callable[[AgainstHolding], bool] | None = None,
) -> dict[str, pp.PassportTest]:
    out = pp.passport(replay, pp.plan_of(axes, pp.SHUFFLES), judge, keep_pct, CAPITAL, MADE)
    assert (out.made, out.keep_pct) == (MADE, keep_pct)
    return {t.id: t for t in out.tests}


def test_each_test_reads_the_share_of_the_sharpe_its_runs_keep() -> None:
    """Costs keep 60%, a bar late 40%; the numbers' shares 0.1 to 0.6, the starts' 0.5 to 0.9."""

    def replay(c: pp.Change) -> pp.Replayed:
        left = 1.0
        if c.costs:
            left = 0.6
        elif c.late:
            left = 0.4
        elif c.axis is not None:
            left = (pp.STEPS.index(c.step) + 1) / 10
        elif c.start:
            left = {0.25: 0.9, 0.5: 0.7, 0.75: 0.5}[c.start]
        elif c.seed is not None:
            left = 0.99 if c.seed >= 2 else 1.01  # two copies of the 50 do better
        return replayed(daily(2 * left))

    t = made(replay, judge=lambda a: (a.strategy.sharpe or 0) > 1.3 * np.sqrt(2.61))
    got = {k: (v.passed, v.runs) for k, v in t.items()}
    assert got == {
        "costs": (True, 1),
        "late": (False, 1),
        "numbers": (False, 6),
        "start": (True, 3),
        "best_part": (t["best_part"].passed, 1),
        "shuffled": (True, 50),
    }
    assert (t["costs"].kept, t["late"].kept) == pytest.approx((0.6, 0.4))
    assert (t["numbers"].kept, t["numbers"].worst) == pytest.approx((0.35, 0.1))
    assert (t["start"].kept, t["start"].worst) == pytest.approx((0.7, 0.5))
    assert t["shuffled"].beaten == pytest.approx(0.96)
    # The judge's Sharpe is between 60% and 70% of the base's 2 (over 100 days).
    assert (t["costs"].roles, t["start"].roles, t["numbers"].roles) == (0, 2, 0)
    assert made(replay, keep_pct=30)["late"].passed is True


def test_a_tie_with_a_copy_counts_half_and_three_better_copies_fail() -> None:
    def replay(better: float) -> Callable[[pp.Change], pp.Replayed]:
        def one(c: pp.Change) -> pp.Replayed:
            left = 0.5
            if c.seed is None or c.seed == 0:
                left = 1.0
            elif c.seed <= better:
                left = 1.1
            return replayed(daily(2 * left))

        return one

    assert made(replay(1))["shuffled"].beaten == pytest.approx((48 + 0.5) / 50)
    assert made(replay(2))["shuffled"].passed is True  # 47.5 of 50: 95%
    assert made(replay(3))["shuffled"].passed is False


def test_a_test_that_cannot_run_says_why_and_a_poor_sharpe_has_no_passport() -> None:
    def replay(c: pp.Change) -> pp.Replayed | None:
        return None if c.axis is not None else replayed(daily(1))

    out = pp.passport(replay, pp.plan_of([0], "On daily bars only"), None, 50, CAPITAL, MADE)
    t = {x.id: x for x in out.tests}
    assert (t["shuffled"].passed, t["shuffled"].why) == (None, "On daily bars only")
    assert (t["numbers"].passed, t["numbers"].why) == (None, "Nothing of it could be changed")
    assert t["costs"].roles is None
    for poor in (daily(-1), np.zeros(100)):
        with pytest.raises(pp.NothingToKeepError, match="not above zero"):
            made(lambda _, x=poor: replayed(x))


def test_without_the_best_part_by_hand() -> None:
    """Eight days in four parts: +5% and +1% is the best one; the rest keep their order."""
    mine = np.array([0.01, 0.0, 0.05, 0.01, -0.02, 0.01, 0.02, 0.0])
    held = np.array([0.02, 0.0, 0.01, 0.01, -0.03, 0.01, 0.01, 0.0])
    a = pp.without_best(replayed(mine, held), CAPITAL)
    left = np.array([0.01, 0.0, -0.02, 0.01, 0.02, 0.0])
    assert a.strategy.total_return == pytest.approx(np.prod(1 + left) - 1)
    assert a.strategy.max_drawdown == pytest.approx(-0.02)
    assert a.buy_and_hold.total_return == pytest.approx(np.prod(1 + np.delete(held, [2, 3])) - 1)
    times = weekdays(8)
    per_year = 7 / (float(times[-1] - times[0]) / lb.YEAR_SECONDS)
    want = left.mean() / left.std(ddof=1) * np.sqrt(per_year)
    assert a.strategy.sharpe == pytest.approx(want)


def test_the_costs_double_and_a_free_run_gets_the_default_commission() -> None:
    twice = pp.doubled(COSTS)
    assert (twice.cost, twice.slippage, twice.borrow) == (0.001, 0.0002, 0.02)
    free = pp.doubled(Settings(capital=1, cost=0, borrow=0.01))
    assert (free.cost, free.slippage, free.borrow) == (0.0005, 0, 0.02)


# --- The replay -----------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def prices() -> list[BarFrame]:
    """The third symbol joins after 900 days."""
    return frames(5, 2600, [0, 0, 900], drift=0.0005)


@pytest.mark.parametrize(
    ("family", "side"),
    [("ma_trend", "long"), ("channel_breakout", "both"), ("rsi_pullback_limit", "long")],
)
def test_a_replay_of_the_choices_is_the_walks_own_account(
    prices: list[BarFrame], family: str, side: Side
) -> None:
    f = next(f for f in families_of(ProfileId.POSITION) if f.id == family)
    listed = [listing(f"S{k}", x) for k, x in enumerate(prices)]
    points = list(f.points(side))[::9]
    holdout = lb.holdout_start(listed)
    walked = lb.walk(
        points, listed, POSITION, Interval.D1, COSTS, holdout, 2, 0.5, key=lambda _: ""
    )
    spans = lb.windows(int(listed[0].frame.time[0]), holdout, 2, 0.5)
    values = {c.first: c.values for c in walked.windows}
    choices = [(s, f.at(side, values[lb.day_of(s[1])])) for s in spans]
    runs = lb.replay(choices, listed, POSITION, Interval.D1, COSTS)
    for a, b in zip(walked.runs, runs, strict=True):
        assert a.equity is not None
        np.testing.assert_array_equal(a.equity, b.equity)
        assert (a.metrics, a.held, a.start, a.trades) == (b.metrics, b.held, b.start, b.trades)
    one, two = (account_of(shares_of(listed, r), CAPITAL, COSTS.calc) for r in (walked.runs, runs))
    assert one == two
    late = lb.replay(choices, listed, POSITION, Interval.D1, COSTS, late=1)
    assert late[0].equity is not None
    assert runs[0].equity is not None
    assert not np.array_equal(late[0].equity, runs[0].equity)
    # A later start is the walk of the later windows.
    shifted = lb.walk(
        points, listed, POSITION, Interval.D1, COSTS, holdout, 2, 0.5, key=lambda _: "", later=0.25
    )
    assert (shifted.windows[0].first - walked.windows[0].first).days in (91, 92)


def test_a_late_signal_acts_a_bar_later_but_not_in_the_next_session() -> None:
    frame = frames(1, 6, [0])[0]
    on = np.array([True, False, True, False, False, True])
    at = np.arange(6.0)
    sig = Signals(on, ~on, on, on, long_at=at)
    got = lb._later(sig, 1, frame, POSITION)  # pyright: ignore[reportPrivateUsage]
    assert got.long_entry.tolist() == [False, True, False, True, False, False]
    assert got.long_exit.tolist() == [False, False, True, False, True, True]
    assert got.short_at is None
    np.testing.assert_array_equal(got.long_at, [np.nan, 0, 1, 2, 3, 4])
    day = PROFILES[ProfileId.DAY]
    sessions = replace(frame, session=np.array([1, 1, 1, 2, 2, 2]))
    got = lb._later(sig, 1, sessions, day)  # pyright: ignore[reportPrivateUsage]
    assert got.long_entry.tolist() == [False, True, False, False, False, False]


# --- The shuffled copies --------------------------------------------------------------------------


def test_the_copies_move_together_and_keep_what_came_before() -> None:
    made = frames(3, 700, [0, 0, 300])
    begin = 200
    copies = shuffled_together(made, begin, 21, seed=4)
    moves = [f.close[1:] / f.close[:-1] for f in made]
    got = [f.close[1:] / f.close[:-1] for f in copies]
    for f, c in zip(made, copies, strict=True):
        np.testing.assert_array_equal(f.time, c.time)
        assert c.close[-1] == pytest.approx(f.close[-1])
    np.testing.assert_allclose(copies[0].close[:begin], made[0].close[:begin])
    # One order for all: where each day of the first symbol came from is where the others' did.
    source = [int(np.argmin(np.abs(moves[0] - x))) for x in got[0]]
    np.testing.assert_allclose(got[1], moves[1][source], rtol=1e-9)
    joined = source[300:]
    assert min(joined) >= 300  # no day from before the third symbol's first bar
    np.testing.assert_allclose(got[2], moves[2][np.array(joined) - 300], rtol=1e-9)
    assert sorted(source) == list(range(699))
    assert source != list(range(699))
    assert not np.array_equal(copies[0].close, shuffled_together(made, begin, 21, 5)[0].close)
