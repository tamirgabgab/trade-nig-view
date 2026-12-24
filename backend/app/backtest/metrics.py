r"""The standard metrics of an equity curve and its trades (B1, ADR 0037). Net: costs are in.

With the capital :math:`E_0` and the equity :math:`E_1 \dots E_N` at each close (B3: from the
capital, so the first bar's fills and move count), bar returns :math:`r_t = E_t / E_{t-1} - 1`,
:math:`B` bars a year (from the data) and :math:`Y` years from the first to the last bar:

* total return :math:`E_N / E_0 - 1`; net profit :math:`E_N - E_0`;
  CAGR :math:`(E_N / E_0)^{1/Y_N} - 1` (the net annual return), over the :math:`N` bars the
  returns span, :math:`Y_N = Y \cdot N / (N - 1)`: :math:`Y` spans only :math:`N - 1` of them
  (one bar's length added, ADR 0054);
* volatility :math:`\sigma \sqrt{B}`, :math:`\sigma` the sample deviation of :math:`r_t` (or the
  population one, ``Calc.sigma``);
* with the excess returns :math:`x_t = r_t - r_{f,b}` (:math:`r_{f,b}` a bar's risk-free rate, 0
  by default, ``app.models.calc``; with interest on idle cash, what that cash earned in the bar,
  :math:`a_t`, and :math:`\sigma` the deviation of :math:`x_t`, ``app.backtest.cash``): Sharpe
  :math:`\bar x / \sigma \cdot \sqrt{B}`;
  Sortino :math:`\bar x / \sqrt{\overline{\min(x_t, 0)^2}} \cdot \sqrt{B}`;
* :math:`B` for those three is ``Calc.annualisation``'s (:func:`metric_bars`; by default the
  measured bars a year, the CAGR's and the engine's);
* drawdown :math:`D_t = E_t / \max_{s \le t} E_s - 1` (the capital a peak too); max drawdown
  :math:`\min_t D_t`; its length: the longest run of bars under a previous peak; Calmar: CAGR over
  :math:`|\min D|`;
* per trade :math:`i` (net return :math:`\rho_i`, profit :math:`\pi_i`): win rate (share with
  :math:`\rho_i > 0`), profit factor :math:`\sum_{\pi>0} \pi / |\sum_{\pi<0} \pi|`, expectancy
  :math:`\bar\rho`, average R (over trades with a stop); exposure: the share of bars in a position.

A value that is not defined (no trades, no losses, a flat curve) is ``None``.

**Ruin.** A short that gaps through its stop can lose more than the capital: the equity then ends
below 0 (a debt, kept as it is, ADR 0053), the drawdown under -100% and the CAGR is not defined.
The returns after a ruin are 0 (``bar_returns``).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from app.models.bars import BarFrame, FloatArray
from app.models.calc import DEFAULT_CALC, Calc

from .cash import earned
from .engine import BoolArray, Settings, Trade, annual

#: A deviation below this is rounding noise (a constant return), not risk.
TINY = 1e-12


@dataclass(frozen=True, slots=True)
class Metrics:
    net_profit: float
    total_return: float
    cagr: float | None
    volatility: float | None
    sharpe: float | None
    sortino: float | None
    max_drawdown: float
    max_drawdown_bars: int
    calmar: float | None
    trades: int
    win_rate: float | None
    profit_factor: float | None
    expectancy: float | None
    avg_r: float | None
    exposure: float


def _defined(x: float) -> float | None:
    return x if math.isfinite(x) else None


def _longest_run(mask: BoolArray) -> int:
    best = run = 0
    for flag in mask.tolist():
        run = run + 1 if flag else 0
        best = max(best, run)
    return best


def span_years(years: float, n: int) -> float:
    """The years :math:`Y_N = Y \\cdot N / (N - 1)` that ``n`` bar returns span: ``years`` (first to
    last bar) spans only ``n - 1`` of them (ADR 0054). The CAGR and the bootstraps' CAGR read it."""
    return years * n / (n - 1) if n > 1 else years


def bar_returns(equity: FloatArray, capital: float) -> FloatArray:
    """The returns of an equity curve from the capital (B3); after a ruin (an equity at 0 or
    below: flat from there), 0. The metrics, the PSR, the DSR and the bootstraps all read these."""
    curve = np.concatenate(([capital], equity))
    with np.errstate(divide="ignore", invalid="ignore"):
        r = curve[1:] / curve[:-1] - 1.0
    return np.where(curve[:-1] > 0, r, 0.0)


def above(r: FloatArray, a: FloatArray) -> FloatArray:
    """The returns ``r`` above the interest ``a`` of the same bars; rounding noise is 0, so an
    account that only held cash has an excess of exactly 0."""
    x = r - a
    return np.where(np.abs(x) < TINY, 0.0, x)


def excess_returns(equity: FloatArray, capital: float, idle: FloatArray | None) -> FloatArray:
    """``bar_returns`` above what idle cash earned (``idle``: ``app.backtest.cash``'s :math:`G` at
    the same closes; None: it earned nothing). The risk-adjusted numbers all read these."""
    r = bar_returns(equity, capital)
    return r if idle is None else above(r, earned(idle))


#: A day of bars this many days apart or more is a week's bar, a month's.
WEEK_GAP, MONTH_GAP = 5, 25


def bars_a_day(frame: BarFrame, start: int, crypto: bool) -> float:
    """The bars a trading day from ``start``: an intraday frame's bars over its sessions (with no
    sessions, a 6.5-hour day over the median gap, a coin's 24 hours); a daily bar 1; a week's 1/5
    (a coin's 1/7) and a month's 1/21 (a coin's 12/365)."""
    if frame.session is not None and len(frame) > start:
        return (len(frame) - start) / len(np.unique(frame.session[start:]))
    t = frame.time[start:]
    gap = float(np.median(np.diff(t))) / 86_400 if len(t) > 1 else 1.0
    if gap >= MONTH_GAP:
        return 12 / 365 if crypto else 1 / 21
    if gap >= WEEK_GAP:
        return 1 / 7 if crypto else 1 / 5
    if 0 < gap < 1:  # intraday with no sessions (a synthetic frame): a 24 h or a 6.5 h day
        return max(1.0, (1.0 if crypto else 6.5 / 24) / gap)
    return 1.0


def metric_bars(calc: Calc, measured: float, frame: BarFrame, start: int, crypto: bool) -> float:
    """The bars a year :math:`B` a run's volatility, Sharpe and Sortino are scaled by
    (``app.models.calc``); ``measured``: the bars over the 365.25-day years they span."""
    if calc.annualisation == "measured":
        return measured
    if calc.annualisation == "calendar_365":
        return measured * 365 / 365.25
    return (365.0 if crypto else 252.0) * bars_a_day(frame, start, crypto)


def compute(
    equity: FloatArray,
    trades: Sequence[Trade],
    in_market: BoolArray,
    years: float,
    bars_per_year: float,
    capital: float,
    calc: Calc = DEFAULT_CALC,
    idle: FloatArray | None = None,
) -> Metrics:
    """The metrics of a run (the module docstring); ``bars_per_year``: the volatility's, the
    Sharpe's and the Sortino's :math:`B` (:func:`metric_bars`); ``idle``: the growth of its idle
    cash (:func:`excess_returns`), taken off in place of ``calc``'s constant rate."""
    e0, en = capital, float(equity[-1])
    curve = np.concatenate(([capital], equity))
    r = bar_returns(equity, capital)
    ddof = 1 if calc.sigma == "sample" else 0
    sd = moved = float(np.std(r, ddof=ddof)) if len(r) > 1 else math.nan
    if idle is not None:
        r = excess_returns(equity, capital, idle)
        sd = float(np.std(r, ddof=ddof)) if len(r) > 1 else math.nan
    elif calc.risk_free_pct and bars_per_year > 0:
        r = r - ((1 + calc.risk_free_pct / 100) ** (1 / bars_per_year) - 1)
    mean = float(np.mean(r)) if len(r) else math.nan
    down = float(np.sqrt(np.mean(np.minimum(r, 0.0) ** 2))) if len(r) else math.nan
    root = math.sqrt(bars_per_year) if bars_per_year > 0 else math.nan
    dd = equity / np.maximum.accumulate(curve)[1:] - 1.0
    mdd = float(dd.min())
    # (E_N / E_0)^(1/Y_N) - 1 through the log: a short span of a big gain is inf, not an error.
    span = span_years(years, len(equity))
    cagr = annual(math.log(en / e0) / span, 1.0) if span > 0 and en > 0 else math.nan
    rets = [t.ret for t in trades]
    wins = sum(t.pnl for t in trades if t.pnl > 0)
    losses = -sum(t.pnl for t in trades if t.pnl < 0)
    rs = [t.r_multiple for t in trades if t.r_multiple is not None]
    return Metrics(
        net_profit=en - e0,
        total_return=en / e0 - 1,
        cagr=_defined(cagr),
        volatility=_defined(moved * root),
        sharpe=_defined(mean / sd * root) if sd > TINY else None,
        sortino=_defined(mean / down * root) if down > TINY else None,
        max_drawdown=mdd,
        max_drawdown_bars=_longest_run(dd < 0),
        calmar=_defined(cagr / -mdd) if mdd < 0 else None,
        trades=len(trades),
        win_rate=sum(x > 0 for x in rets) / len(rets) if rets else None,
        profit_factor=wins / losses if losses > 0 else None,
        expectancy=float(np.mean(rets)) if rets else None,
        avg_r=float(np.mean(rs)) if rs else None,
        exposure=float(np.mean(in_market)) if len(in_market) else 0.0,
    )


def buy_and_hold(
    open_: FloatArray,
    close: FloatArray,
    settings: Settings,
    *,
    whole_units: bool = False,
    spreads: tuple[float, float] = (0.0, 0.0),
    halves: tuple[float, float] = (0.0, 0.0),
    idle: FloatArray | None = None,
) -> tuple[FloatArray, float, float, float]:
    """Equity of buying with all the capital at the first open and selling at the last close, each
    fill paying the engine's costs (``spreads``: the high - low of the bar before each fill, for a
    slippage by range, B3; ``halves``: half the measured bid-ask spread at each fill, A4b); and the
    units, the buy and the sell price. No unit bought (whole units dearer than the capital): the
    capital stays cash. The cash left earns ``idle``'s growth (BT1; None: nothing)."""
    s = settings
    buy = s.slipped(float(open_[0]), 1, spreads[0], halves[0])
    sell = s.slipped(float(close[-1]), -1, spreads[1], halves[1])
    units = s.capital / buy
    units = math.floor(units) if whole_units else units
    left = s.capital - units * buy - s.fee(units, units * buy) if units > 0 else s.capital
    cash = np.full(len(close), float(left))
    if idle is not None and left > 0:
        cash *= idle
    if units <= 0:
        return cash, 0.0, buy, sell
    equity = cash + units * close
    equity[-1] = cash[-1] + units * sell - s.fee(units, units * sell)
    return equity, units, buy, sell


@dataclass(frozen=True, slots=True)
class TradeStats:
    """The closed trades of one side (or both), as the Performance table shows them (B2). Returns
    are each trade's net return; a win is a return above zero, as in ``compute``."""

    trades: int
    net_profit: float
    win_rate: float | None
    profit_factor: float | None
    avg_return: float | None
    avg_win: float | None
    avg_loss: float | None
    best: float | None
    worst: float | None
    avg_bars: float | None


def trade_stats(trades: Sequence[Trade]) -> TradeStats:
    """``TradeStats`` of ``trades`` (``None`` where there is nothing to average)."""
    rets = [t.ret for t in trades]
    won = [r for r in rets if r > 0]
    lost = [r for r in rets if r <= 0]
    gains = sum(t.pnl for t in trades if t.pnl > 0)
    losses = -sum(t.pnl for t in trades if t.pnl < 0)
    return TradeStats(
        trades=len(trades),
        net_profit=float(sum(t.pnl for t in trades)),
        win_rate=len(won) / len(rets) if rets else None,
        profit_factor=gains / losses if losses > 0 else None,
        avg_return=float(np.mean(rets)) if rets else None,
        avg_win=float(np.mean(won)) if won else None,
        avg_loss=float(np.mean(lost)) if lost else None,
        best=max(rets) if rets else None,
        worst=min(rets) if rets else None,
        avg_bars=float(np.mean([t.bars for t in trades])) if trades else None,
    )
