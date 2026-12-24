r"""Research in depth on one backtest (P4 C2, ADR 0041): the pure parts.

The API (``app.api.research``) runs the engine many times; here are the pieces that need no bars:

* **Years:** a calendar year's return :math:`E_{\text{last}(y)} / E_{\text{last}(y-1)} - 1`, from
  the equity at the year's last close and at the previous year's (the first equity for the first
  year), for the strategy and for buy-and-hold; trades counted in the year they were entered.
* **Break-even cost:** along the costs tried (ascending), where the total return first falls to
  zero, linearly between the two costs around it.
* **Variations:** every number of the strategy (an indicator's ``int``/``float`` parameter, a
  threshold of ``gt``/``lt``/``crosses_*``, an exit level, the time stop, the trade cap, a Python
  file's parameters) moved by each of ``STEPS`` one at a time, rounded for integers, clamped to the
  parameter's range; a value equal to one already tried is not run again. Each one is counted.
* **Regimes:** each trade under the market regime (``regime`` indicator: +1 trend, 0 random, -1
  mean reversion) at the bar its entry was decided on (the bar before the fill): what was known.
* **Volatility:** each trade under the tercile of the volatility forecast (HAR, B3's sizing) at
  the bar its entry was decided on; the terciles split the forecasts of the bars traded (B4).
* **Luck:** the share of shuffled copies (ADR 0034) whose total return is below the real one (a
  tie counts half); a copy shuffles the days traded only, after the real warm-up (ADR 0053).
* **Summary:** the template sentences, from the numbers only (the past tense, no promise).
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import statistics
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, Field

from app.analysis.conditions import Condition
from app.analysis.regime import LABELS, Label
from app.display import fmt
from app.indicators.catalog import get_spec
from app.indicators.registry import ParamSpec, ParamValue, resolve_params, resolve_values
from app.models.bars import FloatArray, IntArray
from app.models.calc import DEFAULT_CALC, Calc
from app.models.settings import HISTORY_BARS

from .engine import Trade
from .metrics import Metrics
from .profiles import PROFILES
from .strategy import RulesStrategy, Strategy, stable_json

#: Each number of the strategy is moved by these fractions, one at a time (the user, 2026-11-28).
STEPS = (-0.5, -0.25, -0.1, 0.1, 0.25, 0.5)
#: Shuffled copies of the symbol for the luck check, and their block length in days (K3).
COPIES = 50
BLOCK_DAYS = 21
#: The cost multiples tried: none, the run's own, twice and four times it; for a run without
#: costs, these costs a fill (%).
COST_MULTIPLES = (0.0, 1.0, 2.0, 4.0)
NO_COST_SWEEP = (0.0, 0.05, 0.1, 0.2)

Regime = Label | Literal["unknown"]
Tercile = Literal["low", "mid", "high", "unknown"]


class YearRow(BaseModel):
    year: int
    strategy: float | None = Field(description="Net return of the year; null after a ruin")
    buy_and_hold: float
    trades: int = Field(description="Entered in the year")


class MonthRow(BaseModel):
    year: int
    month: int = Field(ge=1, le=12)
    strategy: float | None = Field(description="Net return of the month; null after a ruin")
    buy_and_hold: float


class CostRow(BaseModel):
    cost_pct: float = Field(description="Per fill, %")
    total_return: float
    cagr: float | None
    trades: int


class VariantRow(BaseModel):
    what: str = Field(
        description="The number moved, e.g. 'rsi[0] length' or 'long.entry[0][0] right'"
    )
    base: float
    value: float
    change: float = Field(description="The step, a fraction of the base (-0.5 .. 0.5)")
    total_return: float
    cagr: float | None
    trades: int


class SymbolRow(BaseModel):
    symbol: str
    total_return: float | None = None
    cagr: float | None = None
    buy_and_hold_cagr: float | None = None
    trades: int | None = None
    note: str | None = Field(default=None, description="Why the symbol was skipped")


class GroupRow(BaseModel):
    trades: int
    win_rate: float | None
    avg_return: float | None = Field(description="Mean net return a trade")
    pnl: float
    share_of_bars: float = Field(description="Of the bars traded, the share in this group")


class RegimeRow(GroupRow):
    regime: Regime


class VolatilityRow(GroupRow):
    tercile: Tercile


class Luck(BaseModel):
    copies: int
    block_days: int
    total_return: float = Field(description="The real run's")
    copy_returns: list[float] = Field(description="Each copy's total return, in seed order")
    better_than: float = Field(description="Share of copies below the real run (ties count half)")


class ResearchResult(BaseModel):
    symbol: str
    interval: str
    #: The newest decision bars the run saw (DEF5); a result saved before saw 250,000.
    history_limit: int = HISTORY_BARS
    #: How its metrics were annualised and measured (DEF6); a result saved before: today's way.
    calc: Calc = DEFAULT_CALC
    first: str = Field(description="First bar traded (as /api/bars gives times)")
    last: str
    bars: int
    strategy: Metrics
    buy_and_hold: Metrics
    years: list[YearRow]
    costs: list[CostRow]
    break_even_cost_pct: float | None = Field(
        description="Per fill, % where the profit above what idle cash alone earned is gone; 0: "
        "not profitable even without commission (the run's other costs kept); "
        "null: still profitable at the highest cost tried"
    )
    variations: list[VariantRow]
    watchlist: list[SymbolRow]
    regimes: list[RegimeRow]
    volatility: list[VolatilityRow] = Field(default_factory=list[VolatilityRow])  # B4
    luck: Luck | None
    luck_note: str | None = Field(description="Why there is no luck check")
    summary: str


# --- Years ----------------------------------------------------------------------------------------


def by_year(
    days: IntArray, equity: FloatArray, hold: FloatArray, entries: Sequence[int], capital: float
) -> list[YearRow]:
    """``days``: the day number of each bar traded (``equity`` and ``hold`` at its close);
    ``entries``: the position of each trade's entry bar among them. The first year starts from
    ``capital`` (its first bar's move and fills count); a year after a ruin has no return."""
    years = days.astype("datetime64[D]").astype("datetime64[Y]").astype(np.int64) + 1970
    entered = years[np.asarray(entries, dtype=np.int64)] if len(entries) else years[:0]
    return [
        YearRow(year=y, strategy=s, buy_and_hold=h, trades=int(np.count_nonzero(entered == y)))
        for y, s, h in _by_period(years, equity, hold, capital)
    ]


def last_days(days: IntArray, daily: IntArray) -> IntArray:
    """The last day of each longer bar from its first ``days``: the last of the ``daily`` days it
    aggregates, the one before the next bar's first. A year or month row counts a week where it
    closes: the week of Mon 2024-12-30 closes on Fri 2025-01-03, in 2025 (V1a-11)."""
    return np.append(daily[np.searchsorted(daily, days[1:]) - 1], daily[-1])


def by_month(
    days: IntArray, equity: FloatArray, hold: FloatArray, capital: float
) -> list[MonthRow]:
    """As ``by_year``, by calendar month (B2's heat map)."""
    months = days.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64)  # from 1970-01
    return [
        MonthRow(year=1970 + m // 12, month=m % 12 + 1, strategy=s, buy_and_hold=h)
        for m, s, h in _by_period(months, equity, hold, capital)
    ]


def _by_period(
    periods: IntArray, equity: FloatArray, hold: FloatArray, capital: float
) -> list[tuple[int, float | None, float]]:
    """(period, the strategy's return, buy-and-hold's) of each period in ``periods`` (one per bar,
    ascending): its last close against the previous period's (the capital for the first)."""
    rows: list[tuple[int, float | None, float]] = []
    e0, h0 = capital, capital
    for p in np.unique(periods).tolist():
        last = int(np.flatnonzero(periods == p)[-1])
        e1, h1 = float(equity[last]), float(hold[last])
        rows.append((int(p), e1 / e0 - 1 if e0 > 0 else None, h1 / h0 - 1))
        e0, h0 = e1, h1
    return rows


# --- Costs ----------------------------------------------------------------------------------------


def break_even(costs: Sequence[float], returns: Sequence[float]) -> float | None:
    """The cost (as ``costs``, ascending) where the total return reaches zero; 0 when it is not
    positive even at the lowest cost; ``None`` when it stays positive at the highest."""
    if returns[0] <= 0:
        return 0.0
    for c0, c1, r0, r1 in zip(costs, costs[1:], returns, returns[1:], strict=False):
        if r0 > 0 >= r1:
            return c0 + (c1 - c0) * r0 / (r0 - r1)
    return None


# --- Variations -----------------------------------------------------------------------------------


Number = tuple[str, float, bool, float | None, float | None, tuple[str | int, ...]]
"""(what, base, integer, low, high, the path to it in the strategy's JSON)."""

#: Operators whose number is a threshold; ``eq`` and ``in`` compare whole numbers (the calendar).
THRESHOLD_OPS = ("gt", "lt", "crosses_above", "crosses_below")


@dataclass(frozen=True, slots=True)
class Variant:
    what: str
    base: float
    value: float
    change: float
    strategy: Strategy


def moved(base: float, step: float, integer: bool, low: float | None, high: float | None) -> float:
    """``base`` moved by ``step`` (a fraction of it), rounded for an integer, inside [low, high]."""
    value = base * (1 + step)
    if integer:
        value = float(round(value))
    if low is not None:
        value = max(value, low)
    if high is not None:
        value = min(value, high)
    return value


def _steps(
    base: float, integer: bool, low: float | None, high: float | None
) -> Iterator[tuple[float, float]]:
    """(step, value) for each step that gives a value not tried yet, inside [low, high] (a zero,
    MACD above 0, has no fraction to move by: none)."""
    seen = {base}
    for step in STEPS:
        value = moved(base, step, integer, low, high)
        if value not in seen:
            seen.add(value)
            yield step, value


def _numeric(p: ParamSpec, params: Mapping[str, ParamValue]) -> float | None:
    """A parameter's number, when it is one and it applies (its switch, if any, is on)."""
    if p.type not in ("int", "float"):
        return None
    if p.requires is not None and params.get(p.requires) in (False, "none"):
        return None
    value = params.get(p.name, p.default)
    return None if isinstance(value, bool | str) else float(value)


def _rule_numbers(strategy: RulesStrategy) -> Iterator[Number]:
    """A rules strategy's indicator parameters and thresholds."""
    for i, ind in enumerate(strategy.indicators):
        spec = get_spec(ind.id)
        params = resolve_params(spec, ind.params)
        for p in spec.params:
            base = _numeric(p, params)
            if base is not None:
                path = ("indicators", i, "params", p.name)
                yield f"{ind.id}[{i}] {p.name}", base, p.type == "int", p.min, p.max, path
    groups: dict[tuple[str, ...], list[list[Condition]]] = {
        ("long", "entry"): strategy.long.entry,
        ("long", "exit"): strategy.long.exit,
        ("short", "entry"): strategy.short.entry,
        ("short", "exit"): strategy.short.exit,
        ("filters",): strategy.filters,
    }
    for prefix, gs in groups.items():
        label = ".".join(prefix)
        for g, group in enumerate(gs):
            for c, cond in enumerate(group):
                if cond.op not in THRESHOLD_OPS:
                    continue
                for name, operand in (("left", cond.left), ("right", cond.right)):
                    if operand.value is not None:  # a zero is a number a sweep may set
                        where = (*prefix, g, c, name, "value")
                        yield f"{label}[{g}][{c}] {name}", operand.value, False, None, None, where


def numbers(
    strategy: Strategy, default_max_trades: int, python_params: Sequence[ParamSpec]
) -> Iterator[Number]:
    """Every number of ``strategy`` a variation may move."""
    if isinstance(strategy, RulesStrategy):
        yield from _rule_numbers(strategy)
    else:
        params = resolve_values(strategy.module, python_params, strategy.params)
        for p in python_params:
            base = _numeric(p, params)
            if base is not None:
                path = ("params", p.name)
                yield f"{strategy.module} {p.name}", base, p.type == "int", p.min, p.max, path
    for name in ("stop", "target", "trailing", "break_even", "second_target"):
        level = getattr(strategy.exits, name)
        if level is not None:
            yield f"exits.{name}", level.value, False, 1e-9, 1000.0, ("exits", name, "value")
    if strategy.exits.time_stop_bars is not None:
        path = ("exits", "time_stop_bars")
        yield "exits.time_stop_bars", strategy.exits.time_stop_bars, True, 1, 10_000, path
    if strategy.exits.first_share is not None:
        path = ("exits", "first_share")
        yield "exits.first_share", strategy.exits.first_share, False, 1.0, 99.0, path
    for name in ("offset", "limit"):  # a priced entry order's (AG1a): numbers to validate too
        level = getattr(strategy.entry, name)
        if level is not None:
            yield f"entry.{name}", level.value, False, 1e-9, 1000.0, ("entry", name, "value")
    if strategy.entry.bars is not None:
        yield "entry.bars", strategy.entry.bars, True, 1, 10_000, ("entry", "bars")
    cap = strategy.max_trades or default_max_trades
    yield "max_trades", cap, True, 1, 10_000, ("max_trades",)


def variants(
    strategy: Strategy, default_max_trades: int, python_params: Sequence[ParamSpec] = ()
) -> list[Variant]:
    """Every number of ``strategy`` moved by each step, one at a time (module docstring)."""
    out: list[Variant] = []
    for what, base, integer, low, high, path in numbers(
        strategy, default_max_trades, python_params
    ):
        for step, value in _steps(base, integer, low, high):
            try:
                moved = with_number(strategy, path, value, integer)
            except ValueError:
                continue  # a value the strategy's own rules refuse (a target past the second)
            out.append(Variant(what, base, value, step, moved))
    return out


def with_number(
    strategy: Strategy, path: Sequence[str | int], value: float, integer: bool
) -> Strategy:
    """``strategy`` with the number at ``path`` (in its JSON) set to ``value`` (validated)."""
    changed: dict[str, Any] = strategy.model_dump(mode="json")
    node: Any = changed
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = int(value) if integer else value
    return type(strategy).model_validate(changed)


def structure_key(strategy: Strategy, python_params: Sequence[ParamSpec] = ()) -> tuple[str, str]:
    """(structure, config): hashes of the strategy without the numbers a variation moves (and its
    size's), and with them; the first groups the trials of one set of rules (B4, ADR 0047). Both
    on its defaults filled in: one configuration however it was written."""
    full = stable_json(strategy)
    del full["description"]
    # The default forecast is left out: the keys of the trials stored before E6 do not move.
    forecast = full["sizing"].pop("forecast")
    if forecast != "har":
        full["sizing"]["forecast"] = forecast
    if isinstance(strategy, RulesStrategy):
        for ind, out in zip(strategy.indicators, full["indicators"], strict=True):
            out["params"] = resolve_params(get_spec(ind.id), ind.params)
    else:
        full["params"] = resolve_values(strategy.module, python_params, strategy.params)
    full["max_trades"] = strategy.max_trades or PROFILES[strategy.profile].default_max_trades
    bare = copy.deepcopy(full)
    for *_, path in numbers(strategy, 1, python_params):
        node: Any = bare
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = None
    bare["sizing"] = {"kind": strategy.sizing.kind, "capped": strategy.sizing.var_cap is not None}
    if forecast != "har":
        bare["sizing"]["forecast"] = forecast

    def digest(d: dict[str, Any]) -> str:
        return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()  # noqa: S324 - a key

    return digest(bare), digest(full)


# --- Regimes and luck -----------------------------------------------------------------------------


def _grouped(
    traded: Sequence[str], labels: Sequence[str], trades: Sequence[Trade], names: Sequence[str]
) -> dict[str, GroupRow]:
    """The trades by their label (``labels``, one a trade), and the share of the bars traded
    (``traded``, one a bar) under each; a label with neither is left out."""
    rows: dict[str, GroupRow] = {}
    for name in names:
        mine = [t for t, lab in zip(trades, labels, strict=True) if lab == name]
        share = traded.count(name) / len(traded) if traded else 0.0
        if not mine and share == 0:
            continue
        rets = [t.ret for t in mine]
        rows[name] = GroupRow(
            trades=len(mine),
            win_rate=sum(r > 0 for r in rets) / len(rets) if rets else None,
            avg_return=statistics.fmean(rets) if rets else None,
            pnl=sum(t.pnl for t in mine),
            share_of_bars=share,
        )
    return rows


def by_regime(
    regime: FloatArray, start: int, trades: Sequence[Trade], decided: Sequence[int]
) -> list[RegimeRow]:
    """Trades by the regime at the bar their entry was decided on (``decided``, one a trade);
    ``regime`` on all the bars, the bars traded from ``start``."""

    def label(x: float) -> Regime:
        return "unknown" if math.isnan(x) else LABELS.get(float(np.sign(x)), "unknown")

    traded = [label(float(x)) for x in regime[start:]]
    labels = [label(float(regime[d])) for d in decided]
    names: list[Regime] = [*LABELS.values(), "unknown"]
    rows = _grouped(traded, labels, trades, names)
    return [RegimeRow(regime=n, **rows[n].model_dump()) for n in names if n in rows]


def by_volatility(
    vol: FloatArray, start: int, trades: Sequence[Trade], decided: Sequence[int]
) -> list[VolatilityRow]:
    """Trades by the tercile of the volatility forecast at the bar their entry was decided on;
    the terciles are those of the forecasts of the bars traded (``vol`` on all the bars)."""
    known = vol[start:][np.isfinite(vol[start:])]
    low, high = np.quantile(known, (1 / 3, 2 / 3)) if len(known) else (math.nan, math.nan)

    def label(x: float) -> Tercile:
        if not math.isfinite(x):
            return "unknown"
        return "low" if x <= low else "mid" if x <= high else "high"

    traded = [label(float(x)) for x in vol[start:]]
    labels = [label(float(vol[d])) for d in decided]
    names: list[Tercile] = ["low", "mid", "high", "unknown"]
    rows = _grouped(traded, labels, trades, names)
    return [VolatilityRow(tercile=n, **rows[n].model_dump()) for n in names if n in rows]


def luck(real: float, copies: Sequence[float]) -> Luck:
    """The real total return against the copies' (a tie counts half)."""
    below = sum(c < real for c in copies) + 0.5 * sum(c == real for c in copies)
    return Luck(
        copies=len(copies),
        block_days=BLOCK_DAYS,
        total_return=real,
        copy_returns=list(copies),
        better_than=below / len(copies),
    )


# --- The summary ----------------------------------------------------------------------------------


def _steps_text() -> str:
    """``STEPS`` in words: "10%, 25% and 50%"."""
    ups = [f"{s * 100:g}%" for s in STEPS if s > 0]
    return ", ".join(ups[:-1]) + f" and {ups[-1]}"


def _pct(x: float | None) -> str:
    return "n/a" if x is None else fmt(x, "fraction")


def summary(r: ResearchResult, cost_pct: float, others: bool = False) -> str:
    """The template: the past tense, numbers only, never a promise (the user, 2026-11-28);
    ``others``: the run pays more than its commission (B3: slippage, a unit, a fill, borrow)."""
    s, h = r.strategy, r.buy_and_hold
    costs = f"{cost_pct:g}% a fill" + (" and the run's other costs" if others else "")
    out = [
        f"From {r.first} to {r.last} ({r.bars} {r.interval} bars), net of {costs}: "
        f"net annual return {_pct(s.cagr)} ({_pct(s.total_return)} in all) against "
        f"{_pct(h.cagr)} for buy-and-hold, over {s.trades} trades, with a deepest fall of "
        f"{_pct(s.max_drawdown)}."
    ]
    if r.years:
        up = sum(y.strategy is not None and y.strategy > 0 for y in r.years)
        beat = sum(y.strategy is not None and y.strategy > y.buy_and_hold for y in r.years)
        out.append(
            f"It made money in {up} of {len(r.years)} calendar years and beat buy-and-hold "
            f"in {beat}."
        )
    top = r.costs[-1].cost_pct if r.costs else cost_pct
    # With interest on idle cash the profit counted is the part above it (BT1).
    paid = r.calc.cash_interest and r.calc.risk_free_pct > 0
    over = " above what idle cash alone earned" if paid else ""
    if r.break_even_cost_pct is None:
        highest = fmt(top, "percent")
        out.append(f"It stayed profitable{over} up to {highest} a fill, the highest cost tried.")
    elif r.break_even_cost_pct == 0:  # the sweep moves only the commission (V1a-10)
        out.append(
            f"It was not profitable{over} even without commission (the other costs kept)."
            if others
            else f"It was not profitable{over} even without costs."
        )
    else:
        cost = fmt(r.break_even_cost_pct, "percent")
        cost = "less than 0.01%" if cost == "0.00%" else f"about {cost}"
        out.append(f"Its profit{over} was gone at {cost} a fill.")
    if r.variations:
        returns = [v.total_return for v in r.variations]
        better = sum(x > s.total_return for x in returns)
        out.append(
            f"{len(returns)} variations were tried (each number moved by {_steps_text()}): "
            f"{better} did better than this one; their median total return was "
            f"{_pct(statistics.median(returns))}."
        )
    ran = [w for w in r.watchlist if w.note is None]
    if ran:
        beat = sum(
            w.cagr is not None and (w.buy_and_hold_cagr is None or w.cagr > w.buy_and_hold_cagr)
            for w in ran
        )
        skipped = len(r.watchlist) - len(ran)
        out.append(
            f"On the watchlist it beat buy-and-hold on {beat} of {len(ran)} other symbols"
            + (f" ({skipped} skipped: see the table)." if skipped else ".")
        )
    groups: list[tuple[str, list[tuple[str, GroupRow]]]] = [
        ("the regime", [(x.regime, x) for x in r.regimes]),
        (
            "the volatility forecast (terciles of the bars traded)",
            [(x.tercile, x) for x in r.volatility],
        ),
    ]
    for by, rows in groups:
        parts = [
            f"{name} {x.trades} trade{'' if x.trades == 1 else 's'}, {_pct(x.avg_return)} a trade"
            for name, x in rows
            if x.trades
        ]
        if parts:
            out.append(f"By {by} when entering: " + "; ".join(parts) + ".")
    if r.luck is not None:
        out.append(
            f"Its total return beat {fmt(r.luck.better_than, 'fraction')} of {r.luck.copies} "
            "shuffled "
            f"copies of {r.symbol} (the days it traded in another order, {r.luck.block_days}-day "
            "blocks)."
        )
    elif r.luck_note:
        out.append(r.luck_note)
    out.append(
        "These are past results: the Evaluate section tests the rules walk-forward and corrects "
        "for every variation tried."
    )
    return " ".join(out)
