"""A model's account against holding, by its role, and the tax estimate (BT1, ADR 0259)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.backtest.account import AgainstHolding, Share, account_of, after_tax, passes
from app.backtest.engine import Trade
from app.backtest.metrics import Metrics, compute
from app.backtest.portfolio import Combined, Sleeve
from app.models.calc import Calc

DAY = 86_400


def _trade(entry: int, exit_: int, pnl: float = 0.0) -> Trade:
    return Trade(
        side=1, entry_index=entry, entry_price=1.0, exit_index=exit_, exit_price=1.0,
        reason="exit", bars=exit_ - entry + 1, pnl=pnl, ret=0.0, r_multiple=None, mae=0.0, mfe=0.0,
    )  # fmt: skip


def _combined(days: list[str], equity: list[float], trades: list[Trade], paid: Any) -> Combined:
    n = len(days)
    times = np.array(days, dtype="datetime64[s]").astype(np.int64)
    none = np.zeros(1, dtype=np.int64)
    return Combined(
        times, np.array(equity), np.zeros(n, dtype=np.bool_), trades, none, none, np.zeros(1), [],
        [], [], np.zeros(1), np.array(paid, dtype=np.float64), None,
    )  # fmt: skip


def test_the_tax_by_hand() -> None:
    """2020: +100, tax 25 from 1,100. 2021: a loss of 100 (in the money left), carried. 2022: +300
    less that loss."""
    c = _combined(
        ["2020-03-01", "2020-12-31", "2021-12-31", "2022-06-01", "2022-12-30"],
        [1_000, 1_100, 1_000, 1_000, 1_300],
        [_trade(0, 1, 100), _trade(2, 2, -100), _trade(3, 4, 300)],
        [0.0] * 5,
    )
    left = 1 - 25 / 1_100
    gain = left * 300 - left * 100
    left -= 0.25 * gain / 1_300
    assert after_tax(c) == pytest.approx(left * 1_300, rel=1e-12)


@settings(max_examples=100, deadline=None)
@given(seed=st.integers(0, 10_000))
def test_the_tax_equals_a_ledger_kept_in_money(seed: int) -> None:
    """The golden model keeps the taxed account itself: each day's growth on the money left."""
    rng = np.random.default_rng(seed)
    days = np.arange("2020-06-01", "2024-03-01", 20, dtype="datetime64[D]")
    n = len(days)
    # A trade every other bar: opened at one close, sold at the next; interest at every close.
    paid = rng.uniform(0, 2, n)
    equity: list[float] = []
    trades: list[Trade] = []
    e = 1_000.0
    for k in range(n):
        e += float(paid[k])
        if k % 2:
            pnl = e * float(rng.normal(0.01, 0.06))
            trades.append(_trade(k - 1, k, pnl))
            e += pnl
        equity.append(e)
    got = after_tax(_combined([str(d) for d in days], equity, trades, paid))
    money, before, gain, loss = 1_000.0, 1_000.0, 0.0, 0.0
    for k in range(n):
        worth = money * equity[k] / before
        gain += worth - money  # everything is realised at each close here
        money, before = worth, equity[k]
        if k == n - 1 or str(days[k + 1])[:4] != str(days[k])[:4]:
            due = gain - loss
            loss = -due if due < 0 else 0.0
            money -= 0.25 * max(due, 0.0)
            gain = 0.0
    assert got == pytest.approx(money, rel=1e-9)


def _share(equity: list[float], held: list[float], trades: list[Trade]) -> Share:
    times = np.arange(len(equity), dtype=np.int64) * 100 * DAY
    return Share(Sleeve(times, np.array(equity), trades, since=0), np.array(held))


def test_the_account_and_holding_share_one_capital() -> None:
    a = _share([100, 100, 120, 120, 120], [100, 110, 120, 130, 140], [_trade(1, 2)])
    b = _share([100, 100, 100, 100, 90], [100, 90, 80, 90, 100], [_trade(3, 4)])
    out = account_of([a, b], 100, Calc())
    assert out is not None
    assert out.strategy.total_return == pytest.approx((50 * 1.2 + 50 - 0.1 * 55) / 100 - 1)
    assert out.buy_and_hold.total_return == pytest.approx(0.2)
    years = 400 / 365.25 * 5 / 4  # five bars of 100 days, as the CAGR counts them (ADR 0270)
    assert out.hold_after_tax == pytest.approx(1.15 ** (1 / years) - 1)
    assert out.buy_and_hold.cagr == pytest.approx(1.2 ** (1 / years) - 1)
    # One year's gain of 10 less the next one's loss of 5.5, taxed in the years they were sold.
    assert out.after_tax is not None
    assert out.after_tax < (out.strategy.cagr or 0)


def test_with_no_gain_to_tax_the_return_after_tax_is_the_return() -> None:
    out = account_of([_share([100, 95, 90], [100, 90, 80], [_trade(1, 2)])], 100, Calc())
    assert out is not None
    assert out.after_tax == pytest.approx(out.strategy.cagr)
    assert out.hold_after_tax == pytest.approx(out.buy_and_hold.cagr)


def test_no_symbol_or_no_time_is_no_account() -> None:
    assert account_of([], 100, Calc()) is None
    assert account_of([_share([100], [100], [])], 100, Calc()) is None


FLAT = compute(np.array([1.0, 1.0]), [], np.zeros(2, dtype=np.bool_), 1.0, 1.0, 1.0)


def _metrics(cagr: float, sharpe: float | None, drawdown: float) -> Metrics:
    return replace(FLAT, cagr=cagr, sharpe=sharpe, max_drawdown=drawdown)


Numbers = tuple[float, float | None, float]  # a year, the Sharpe, the deepest fall


def _account(mine: Numbers, held: Numbers) -> AgainstHolding:
    return AgainstHolding(
        strategy=_metrics(*mine), buy_and_hold=_metrics(*held), after_tax=None, hold_after_tax=None
    )


@pytest.mark.parametrize(
    ("mine", "beat", "risk"),
    [
        ((0.12, 0.5, -0.5), True, False),  # more money, no less risk
        ((0.07, 0.9, -0.2), False, True),  # less money, far less risk for it
        ((0.07, 0.9, -0.26), False, False),  # its fall is over half of holding's
        ((0.07, 0.6, -0.1), False, False),  # no better for its risk than holding
        ((0.02, None, 0.0), False, False),  # it never trades: cash cuts no risk
        ((0.10, 0.9, -0.25), False, True),  # a tie is not a win; exactly half is within
    ],
)
def test_each_role_asks_its_own(mine: Numbers, beat: bool, risk: bool) -> None:
    account = _account(mine, (0.10, 0.6, -0.5))
    assert (passes("beat", 50, account), passes("risk", 50, account)) == (beat, risk)


def test_the_threshold_is_the_runs() -> None:
    account = _account((0.07, 0.9, -0.3), (0.10, 0.6, -0.5))
    assert not passes("risk", 50, account)
    assert passes("risk", 60, account)
