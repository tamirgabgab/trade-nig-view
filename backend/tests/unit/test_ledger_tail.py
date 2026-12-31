"""RM6 (ADR 0236): a week's and a month's VaR, and the walks that test a VaR on the past, against
scalar-loop golden models, the Risk tab's own number, and properties.

The golden models read closes from dictionaries day by day and use no array: plain sums for the
moments, a sorted list for the quantile, the EWMA recursion written out.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from statistics import NormalDist

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as hst

from app.analysis import portfolio_risk
from app.analysis.risk import christoffersen, kupiec
from app.ledger import performance as perf
from app.ledger import risk, stress, tail
from app.ledger.allocation import CASH, Position
from app.ledger.book import Txn
from tests.unit.test_ledger_stress import (
    END,
    FX,
    RATE,
    SPY,
    Closes,
    always,
    carried,
    cash,
    held,
    none,
    prices,
    table,
    walk,
    weekdays,
)

LEVEL, LAM = 0.95, 0.94
MODEL = tail.Model(LEVEL, 252, "sample", LAM)
FIRST = date(2010, 1, 4)
Z = NormalDist().inv_cdf(LEVEL)
BEYOND = math.exp(-Z * Z / 2) / math.sqrt(2 * math.pi) / (1 - LEVEL)

US = walk(11, FIRST, sd=0.015)
BANK = walk(12, FIRST, sd=0.012)
#: Tel Aviv and New York do not trade the same days.
TASE = {d: v for d, v in BANK.items() if d.toordinal() % 7 != 5}
NYSE = {d: v for d, v in US.items() if d.toordinal() % 13 != 0}
PRICES = table(SPY=prices(SPY), US=prices(NYSE), BANK=prices(TASE, "ILS"))
LINES = [held("US", 5000), held("BANK", 3000, "ILS"), cash(1000, "USD"), cash(1000, "ILS")]
WEIGHTS = (0.5, 0.3, 0.1)


def build(lines: Sequence[Position], price_of: perf.PriceOf = PRICES) -> stress.Portfolio:
    return stress.portfolio(lines, price_of, FX, none, END)


def ready(
    lines: Sequence[Position] = LINES, price_of: perf.PriceOf = PRICES
) -> tuple[stress.Portfolio, tail.Paths, tail.Held]:
    p = build(lines, price_of)
    return p, tail.paths(p, price_of, FX), tail.today(p)


# The golden models


def of(closes: Closes, day: date) -> float:
    got = carried(closes, day)
    assert got is not None
    return got


def shekel_ratios(a: date, b: date) -> tuple[float, float, float]:
    """Each column's shekel growth from the close of ``a`` to that of ``b``."""
    x = of(RATE, b) / of(RATE, a)
    return of(NYSE, b) / of(NYSE, a) * x, of(TASE, b) / of(TASE, a), x


def golden_normal(made: list[float]) -> tuple[float, float]:
    mean = sum(made) / len(made)
    sd = math.sqrt(sum((v - mean) ** 2 for v in made) / len(made))
    return -mean + Z * sd, -mean + BEYOND * sd


def golden_quantile(losses: list[float]) -> tuple[float, float]:
    s = sorted(losses)
    h = (len(s) - 1) * LEVEL
    var = s[int(h)] + (h - int(h)) * (s[int(h) + 1] - s[int(h)])
    beyond = [v for v in s if v >= var]
    return var, sum(beyond) / len(beyond)


def golden_rescaled(r: list[float]) -> list[float]:
    """The returns at the volatility of the day after them."""
    v = sum(x * x for x in r) / len(r)
    known: list[float] = []
    for x in r:
        known.append(v)
        v = LAM * v + (1 - LAM) * x * x
    return [x * math.sqrt(v / k) for x, k in zip(r, known, strict=True)]


def golden_period(days: list[date], h: int) -> tuple[tuple[float, float], tuple[float, float]]:
    """((VaR, ES) Normal, the same of the filtered historical) of ``h`` weekdays read from the
    closes ``days``."""
    made = [
        sum(w * (g - 1) for w, g in zip(WEIGHTS, shekel_ratios(a, b), strict=True))
        for a, b in zip(days, days[h:], strict=False)
    ]
    steps = [shekel_ratios(a, b) for a, b in itertools.pairwise(days)]
    scaled = [golden_rescaled([math.log(s[j]) for s in steps]) for j in range(len(WEIGHTS))]
    losses = [
        -sum(w * (math.exp(sum(c[n : n + h])) - 1) for w, c in zip(WEIGHTS, scaled, strict=True))
        for n in range(len(steps) - h + 1)
    ]
    return golden_normal(made), golden_quantile(losses)


def golden_day(days: list[date]) -> tuple[tuple[float, float], tuple[float, float]]:
    """The same of a day, from the closes ``days`` of the days all traded."""
    steps = [[g - 1 for g in shekel_ratios(a, b)] for a, b in itertools.pairwise(days)]
    made = [sum(w * r for w, r in zip(WEIGHTS, s, strict=True)) for s in steps]
    scaled = [golden_rescaled([s[j] for s in steps]) for j in range(len(WEIGHTS))]
    losses = [
        -sum(w * c[n] for w, c in zip(WEIGHTS, scaled, strict=True)) for n in range(len(steps))
    ]
    return golden_normal(made), golden_quantile(losses)


def common() -> list[date]:
    return [d for d in weekdays(FIRST, END) if d in NYSE and d in TASE and d in RATE]


@pytest.mark.parametrize(("ahead", "h", "window"), [("week", 5, 522), ("month", 21, 2088)])
def test_a_week_and_a_month_are_the_golden_models(ahead: tail.Ahead, h: int, window: int) -> None:
    _, paths, today = ready()
    found = tail.Walk(paths, today, ahead, MODEL, real=False).last()
    assert found is not None
    live, got = found
    assert len(live) == 3
    assert got.covered == 10_000
    days = weekdays(FIRST, END)[-window - 1 :]
    assert date.fromordinal(int(paths.grid[got.first])) == days[0]
    assert got.periods == window - h + 1
    normal, historical = golden_period(days, h)
    assert (got.var[0], got.es[0]) == pytest.approx(normal, rel=1e-9)
    assert (got.var[1], got.es[1]) == pytest.approx(historical, rel=1e-9)


def test_the_last_forecast_of_the_day_is_the_number_of_the_risk_tab() -> None:
    model = tail.Model(LEVEL, 252, "ledoit_wolf", LAM)
    _, paths, today = ready()
    shown = risk.risk(LINES, PRICES, FX, LEVEL, 252, "ledoit_wolf", LAM)
    found = tail.Walk(paths, today, "day", model, real=True).last()
    assert found is not None
    got = found[1]
    assert shown.var_normal is not None
    assert got.var.tolist() == pytest.approx([shown.var_normal, shown.var_historical], rel=1e-9)
    assert got.es.tolist() == pytest.approx([shown.es_normal, shown.es_historical], rel=1e-9)
    assert got.covered == shown.covered
    assert got.periods == shown.periods


def test_the_day_reads_a_young_holding_as_the_risk_tab_does() -> None:
    """A holding of 100 days shortens the window; its stand-in is not in the day's number."""
    young = {d: v for d, v in US.items() if d > END - timedelta(days=140)}
    price_of = table(SPY=prices(SPY), NEW=prices(young), BANK=prices(TASE, "ILS"))
    lines = [held("NEW", 5000), held("BANK", 3000, "ILS")]
    p = stress.portfolio(lines, price_of, FX, always(stress.StandIn("SPY", "asis")), END)
    paths, today = tail.paths(p, price_of, FX), tail.today(p)
    shown = risk.risk(lines, price_of, FX, LEVEL, 252, "sample", LAM)
    assert shown.periods < 100
    found = tail.Walk(paths, today, "day", MODEL, real=True).last()
    assert found is not None
    assert found[1].periods == shown.periods
    assert found[1].var[0] == pytest.approx(shown.var_normal, rel=1e-9)
    # On the path its stand-in fills the window, and a week needs it.
    longer = tail.Walk(paths, today, "day", MODEL, real=False).last()
    assert longer is not None
    assert longer[1].periods == 252
    week = tail.Walk(paths, today, "week", MODEL, real=False).last()
    assert week is not None
    assert len(week[0]) == 2


def test_the_walk_of_the_day_is_the_golden_models() -> None:
    _, paths, today = ready()
    days = common()
    begin = days[-301]
    got = tail.walk(
        paths,
        today,
        "day",
        MODEL,
        real=True,
        begin=int(np.searchsorted(paths.grid, begin.toordinal())),
    )
    assert got is not None
    hits: list[tuple[bool, bool]] = []
    deep = [0.0, 0.0]
    for n in range(len(days) - 301, len(days) - 1):
        forecast = golden_day(days[n - 252 : n + 1])
        loss = -sum(
            w * (g - 1) for w, g in zip(WEIGHTS, shekel_ratios(days[n], days[n + 1]), strict=True)
        )
        hits.append((loss > forecast[0][0], loss > forecast[1][0]))
        for k, (var, es) in enumerate(forecast):
            deep[k] += loss / es if loss > var else 0.0
    assert (got.start, got.end) == (begin, days[-1])
    assert (got.measured, got.stood_in) == (1.0, 0.0)
    for k, t in enumerate(got.tested):
        mine = [h[k] for h in hits]
        assert (t.periods, t.broken) == (300, sum(mine))
        assert t.expected == pytest.approx(15)
        assert t.kupiec == kupiec(sum(mine), 300, 1 - LEVEL)
        assert t.christoffersen == christoffersen(np.array(mine))
        assert t.z2 == pytest.approx(1 - deep[k] / 15, rel=1e-9)


def test_the_walk_of_a_week_takes_periods_that_do_not_overlap() -> None:
    _, paths, today = ready()
    days = weekdays(FIRST, END)
    begin = len(days) - 101
    got = tail.walk(
        paths,
        today,
        "week",
        MODEL,
        real=False,
        begin=int(np.searchsorted(paths.grid, days[begin].toordinal())),
    )
    assert got is not None
    broken = [0, 0]
    for n in range(begin, len(days) - 5, 5):
        normal, historical = golden_period(days[n - 522 : n + 1], 5)
        loss = -sum(
            w * (g - 1) for w, g in zip(WEIGHTS, shekel_ratios(days[n], days[n + 5]), strict=True)
        )
        broken[0] += loss > normal[0]
        broken[1] += loss > historical[0]
    assert [t.periods for t in got.tested] == [20, 20]
    assert [t.broken for t in got.tested] == broken
    assert {t.verdict for t in got.tested} == {"few"}


@pytest.mark.parametrize("ahead", ["day", "week", "month"])
def test_a_forecast_reads_nothing_after_its_close(ahead: tail.Ahead) -> None:
    cut = END - timedelta(days=200)

    def after(closes: Closes) -> Closes:
        return {d: v * (3 if d > cut else 1) for d, v in closes.items()}

    changed = table(SPY=prices(SPY), US=prices(after(NYSE)), BANK=prices(after(TASE), "ILS"))
    found: list[tail.Forecast] = []
    for price_of in (PRICES, changed):
        _, paths, today = ready(price_of=price_of)
        w = tail.Walk(paths, today, ahead, MODEL, real=False)
        at = w.live(int(np.searchsorted(paths.grid, cut.toordinal(), side="right")) - 1)
        assert at is not None
        got = w.forecast(*at)
        assert got is not None
        found.append(got)
    assert found[0].var.tolist() == found[1].var.tolist()
    assert found[0].es.tolist() == found[1].es.tolist()


def test_own_prices_only_and_the_stand_ins() -> None:
    """Since the start a stand-in's months are outcomes too; with own prices only a holding joins at
    its first one, and until then the weights are the rest's."""
    young = {d: v for d, v in US.items() if d >= date(2022, 1, 3)}
    price_of = table(SPY=prices(SPY), NEW=prices(young), BANK=prices(BANK, "ILS"))
    lines = [held("NEW", 4000), held("BANK", 6000, "ILS")]
    p = stress.portfolio(lines, price_of, FX, always(stress.StandIn("SPY", "asis")), END)
    paths, today = tail.paths(p, price_of, FX), tail.today(p)
    begin = int(np.searchsorted(paths.grid, date(2019, 1, 7).toordinal()))
    long = tail.walk(paths, today, "week", MODEL, real=False, begin=begin)
    own = tail.walk(paths, today, "week", MODEL, real=True, begin=begin)
    assert long is not None
    assert own is not None
    assert (long.measured, own.stood_in) == (1.0, 0.0)
    before = sum(d < date(2022, 1, 3) for d in weekdays(date(2019, 1, 7), END)[:-5:5])
    n = own.tested[0].periods
    assert long.stood_in == pytest.approx(0.4 * before / n)
    assert own.measured == pytest.approx((0.6 * before + n - before) / n)


def test_less_than_half_measured_is_not_tested() -> None:
    young = {d: v for d, v in US.items() if d >= date(2024, 1, 1)}
    price_of = table(SPY=prices(SPY), NEW=prices(young), BANK=prices(BANK, "ILS"))
    lines = [held("NEW", 6000), held("BANK", 4000, "ILS")]
    p, paths, today = ready(lines, price_of)
    assert len(p.columns) == 2
    got = tail.walk(paths, today, "day", MODEL, real=True, begin=0)
    assert got is not None
    assert got.start >= date(2024, 1, 1) + timedelta(days=60 * 7 // 5)
    assert got.measured == 1.0
    assert tail.Walk(paths, today, "week", MODEL, real=False).last() is None


def test_what_never_moved_stays_still_and_a_still_portfolio_has_no_number() -> None:
    flat = dict.fromkeys(US, 100.0)
    price_of = table(SPY=prices(SPY), FLAT=prices(flat, "ILS"), BANK=prices(BANK, "ILS"))
    _, paths, today = ready([held("FLAT", 5000, "ILS"), held("BANK", 5000, "ILS")], price_of)
    for ahead in ("day", "week"):
        found = tail.Walk(paths, today, ahead, MODEL, real=False).last()
        assert found is not None
        assert np.isfinite(found[1].var).all()
        assert (found[1].var > 0).all()
    _, paths, today = ready([held("FLAT", 5000, "ILS")], price_of)
    assert tail.Walk(paths, today, "week", MODEL, real=False).last() is None
    assert tail.walk(paths, today, "week", MODEL, real=False, begin=9000) is None


def test_the_verdicts() -> None:
    assert tail.verdict(0, 4.9, 0.001) == "few"
    assert tail.verdict(20, 10, 0.01) == "low"
    assert tail.verdict(2, 10, 0.01) == "high"
    assert tail.verdict(12, 10, 0.05) == "holds"


def test_deeper_losses_than_the_es_are_found() -> None:
    """Calm Normal days hold; the same days with each break 1.7 times as deep are caught by the
    depth, not by the count."""
    rng = np.random.default_rng(5)
    days = weekdays(date(2012, 1, 2), END)
    calm = rng.normal(0, 0.01, len(days))
    deep = np.where(calm < -0.018, calm * 1.7, calm)

    def tested(r: np.ndarray) -> tail.Tested:
        closes = dict(zip(days, (100 * np.cumprod(1 + r)).tolist(), strict=True))
        price_of = table(SPY=prices(SPY), X=prices(closes, "ILS"))
        _, paths, today = ready([held("X", 1000, "ILS")], price_of)
        got = tail.walk(paths, today, "day", MODEL, real=True, begin=0)
        assert got is not None
        return got.tested[0]

    right, wrong = tested(calm), tested(deep)
    assert right.verdict == "holds"
    assert right.z2_p > 0.05
    assert wrong.verdict != "low"
    assert wrong.z2 < right.z2
    assert wrong.z2_p < 0.05


@settings(max_examples=20, deadline=None)
@given(
    hst.lists(hst.floats(100, 1e6), min_size=3, max_size=3), hst.floats(0, 1e6), hst.floats(0.01, 9)
)
def test_the_number_is_of_the_weights_alone(v: list[float], idle: float, by: float) -> None:
    def last(scale: float) -> tail.Forecast:
        lines = [
            held("US", v[0] * scale),
            held("BANK", v[1] * scale, "ILS"),
            cash(v[2] * scale, "USD"),
            cash(idle * scale, "ILS"),
        ]
        _, paths, today = ready(lines)
        found = tail.Walk(paths, today, "week", MODEL, real=False).last()
        assert found is not None
        return found[1]

    a, b = last(1), last(by)
    assert a.var.tolist() == pytest.approx(b.var.tolist(), rel=1e-9)
    assert (a.es >= a.var).all()


# The portfolio as it was

ACCOUNT = perf.Account(1, "brokerage", "USD")


def txn(kind: str, day: date, **fields: object) -> Txn:
    return Txn(id=0, account_id=1, day=day, kind=kind, currency="USD", **fields)  # pyright: ignore[reportArgumentType]


def test_the_portfolio_as_it_was_holds_each_close_what_was_held() -> None:
    first, sold = date(2023, 1, 2), date(2024, 3, 5)
    txns = [
        txn("deposit", first, amount=100_000.0),
        txn("buy", first, symbol="US", units=5.0, amount=5.0 * of(US, first)),
        txn(
            "buy", date(2024, 1, 3), symbol="SPY", units=1.0, amount=1.0 * of(SPY, date(2024, 1, 3))
        ),
        txn("sell", sold, symbol="US", units=5.0, amount=5.0 * of(US, sold)),
    ]
    price_of = table(SPY=prices(SPY), US=prices(US))
    days = perf.calendar(first, END)
    x = np.array([of(RATE, d) for d in days])
    series = tail.lines([ACCOUNT], txns, days, price_of, x, lambda _: (None, None))
    p, then = tail.held(series, first, price_of, lambda lines: build(lines, price_of))
    column = {c.name: j for j, c in enumerate(p.columns)}
    assert set(column) == {"US", "SPY", "USD cash"}
    values = perf.values(ACCOUNT, txns, days, price_of, x)
    for day in (first, date(2023, 8, 9), date(2024, 1, 3), date(2024, 3, 4), sold, END):
        row = int(np.searchsorted(p.grid, day.toordinal()))
        rate = of(RATE, day)
        us = 5 * of(US, day) * rate if day < sold else 0.0
        assert then.values[row, column["US"]] == pytest.approx(us)
        assert then.total[row] == pytest.approx(values.usd[(day - first).days] * rate)
        assert then.values[row].sum() == pytest.approx(then.total[row])
    before = int(np.searchsorted(p.grid, first.toordinal())) - 1
    assert then.total[before] == 0
    paths = tail.paths(p, price_of, FX)
    got = tail.walk(paths, then, "day", MODEL, real=True, begin=before + 1)
    assert got is not None
    assert got.start == first
    # The first outcome: what was held at the first close, moved to the second.
    w = tail.Walk(paths, then, "day", MODEL, real=True)
    at = w.live(before + 1)
    assert at is not None
    assert [p.columns[j].name for j in at[0]] == ["US", "USD cash"]


def test_a_fund_enters_by_todays_basket() -> None:
    basket = perf.Basket((("US", 0.5), ("BANK", 0.3)), cash=0.2, hedged=1.0)
    fund = perf.Account(1, "pension", "ILS", basket=basket)
    first = date(2024, 1, 1)
    txns = [Txn(id=0, account_id=1, day=first, kind="balance", currency="ILS", amount=10_000.0)]
    days = perf.calendar(first, END)
    x = np.array([of(RATE, d) for d in days])
    series = tail.lines([fund], txns, days, PRICES, x, lambda _: (None, None))
    p, then = tail.held(series, first, PRICES, build)
    row = int(np.searchsorted(p.grid, first.toordinal()))
    assert {(c.name, c.k) for c in p.columns} == {("US", 0.0), ("BANK", 0.0)}
    assert sorted(then.values[row]) == pytest.approx([3000, 5000])
    assert then.riskless[row] == pytest.approx(2000)
    assert then.total[row] == pytest.approx(10_000)
    end = perf.values(fund, txns, days, PRICES, x).ils[-1]
    assert then.total[-1] == pytest.approx(end)


def test_what_has_no_prices_is_in_the_whole_and_not_measured() -> None:
    series = [
        (held("US", 0), np.full(400, 600.0)),
        (held("GONE", 0), np.full(400, 400.0)),
        (Position(2, None, "ILS", 0, cash(1, "ILS").groups), np.zeros(400)),
    ]
    first = END - timedelta(days=399)
    p, then = tail.held(series, first, PRICES, build)
    assert [name for name, _, _ in p.excluded] == ["GONE"]
    assert CASH == "Cash"
    got = tail.walk(
        tail.paths(p, PRICES, FX),
        then,
        "day",
        MODEL,
        real=True,
        begin=int(np.searchsorted(p.grid, first.toordinal())),
    )
    assert got is not None
    assert got.measured == pytest.approx(0.6)


@pytest.mark.parametrize("lam", [0.5, 0.94, 0.999])
def test_the_ewma_in_blocks_is_the_recursion(lam: float) -> None:
    r = np.random.default_rng(3).normal(0, 0.01, (1203, 2))
    past, now = portfolio_risk.ewma_sigma(r, lam)
    for j in range(2):
        v = float((r[:, j] ** 2).sum()) / len(r)
        for t in range(len(r)):
            assert past[t, j] == pytest.approx(math.sqrt(v), rel=1e-11)
            v = lam * v + (1 - lam) * float(r[t, j]) ** 2
        assert now[j] == pytest.approx(math.sqrt(v), rel=1e-11)


def test_a_security_sold_whose_prices_then_end_does_not_end_the_walk() -> None:
    """Sold at its last price, ten days before the end: the close with it has no next one that both
    traded, and the ones after it are tested."""
    first, last = date(2023, 1, 2), END - timedelta(days=10)
    price_of = table(SPY=prices(SPY), GONE=prices({d: v for d, v in US.items() if d <= last}))
    day = np.arange((END - first).days + 1)
    series = [
        (held("GONE", 0), np.where(day <= (last - first).days, 600.0, 0.0)),
        (held("SPY", 0), np.full(len(day), 1000.0)),
    ]
    p, then = tail.held(series, first, price_of, lambda x: build(x, price_of))
    assert not p.excluded
    at = int(np.searchsorted(p.grid, first.toordinal()))
    got = tail.walk(tail.paths(p, price_of, FX), then, "day", MODEL, real=True, begin=at)
    assert got is not None
    assert got.end == END
    # A security with no price for two weeks has no path: it is in the share not measured.
    old = table(SPY=prices(SPY), GONE=prices({d: v for d, v in US.items() if d.year < 2025}))
    p, then = tail.held(series, first, old, lambda x: build(x, old))
    assert [name for name, _, _ in p.excluded] == ["GONE"]
    got = tail.walk(tail.paths(p, old, FX), then, "day", MODEL, real=True, begin=at)
    assert got is not None
    assert got.measured < 0.7


@pytest.mark.parametrize(("breaks", "together"), [("apart", False), ("in twos", True)])
def test_breaks_that_never_follow_one_another_do_not_come_together(
    breaks: str, together: bool
) -> None:
    """Christoffersen's p is below 0.05 both ways."""
    loss = np.zeros(1300)
    loss[::20] = 2.0
    if breaks == "in twos":
        loss[::40], loss[1::40] = 2.0, 2.0
        loss[20::40] = 0.0
    ones = np.ones(1300)
    got = tail.tested_by("normal", loss, ones, ones, np.zeros(10), 0.05)
    assert got.christoffersen < 0.05
    assert got.together is together


def test_shekels_no_price_moves_count_in_the_half_that_must_be_measured() -> None:
    """RM11's review: a pension of 80% with no basket beside VOO was "holds", on a fifth of it."""
    p, paths, today = ready([held("US", 2000), held("NONE", 8000, "ILS")])
    assert [name for name, _, _ in p.excluded] == ["NONE"]
    assert tail.walk(paths, today, "day", MODEL, real=True, begin=0) is None
    assert tail.Walk(paths, today, "week", MODEL, real=False).last() is not None  # shown, untested


def test_typed_prices_are_in_no_days_walk() -> None:
    """They are a week apart: no day's move of theirs is known, on the Risk tab or here."""
    weekly = {d: v for d, v in BANK.items() if d.weekday() == 3}
    typed = replace(prices(weekly, "ILS"), typed=True)
    price_of = table(SPY=prices(SPY), US=prices(NYSE), OWN=typed)
    lines = [held("US", 7000), held("OWN", 3000, "ILS")]
    _, paths, today = ready(lines, price_of)
    found = tail.Walk(paths, today, "day", MODEL, real=True).last()
    shown = risk.risk(lines, price_of, FX, LEVEL, 252, "sample", LAM)
    assert found is not None
    assert (found[0], found[1].covered) == ([0], 7000)
    assert found[1].var[0] == pytest.approx(shown.var_normal, rel=1e-9)
    # A week's is known.
    week = tail.Walk(paths, today, "week", MODEL, real=False).last()
    assert week is not None
    assert week[1].covered == 10_000


def test_securities_restored_every_month_against_a_scalar_model() -> None:
    """From 2010 on two shares, a third joining at the end of the month its prices start in."""
    young = {d: v for d, v in walk(13, date(2012, 7, 10), sd=0.01).items() if d.day != 3}
    table_of = table(
        SPY=prices(SPY), US=prices(NYSE), BANK=prices(TASE, "ILS"), YOUNG=prices(young, "ILS")
    )
    lines = [*LINES, held("YOUNG", 4000, "ILS"), held("GONE", 500, "ILS")]
    p = stress.portfolio(lines, table_of, FX, none, END)
    first = date(2010, 6, 16)
    days, level = tail.restored(p, tail.paths(p, table_of, FX).level, first)

    def close(name: str, day: date) -> float | None:
        if name == "US":
            a, b = carried(NYSE, day), carried(RATE, day)
            return None if a is None or b is None else a * b
        return carried(TASE if name == "BANK" else young, day)

    weights = {"US": 5000.0, "BANK": 3000.0, "YOUNG": 4000.0}
    units: dict[str, float] = {}
    got = dict(zip(days.tolist(), level.tolist(), strict=True))
    value, before = 1.0, first
    assert got[first.toordinal()] == 1
    for day in [first, *weekdays(first + timedelta(1), END)]:
        if units:
            value = sum(n * (close(s, day) or 0.0) for s, n in units.items())
            assert got[day.toordinal()] == pytest.approx(value, rel=1e-9)
        after = day + timedelta(1)
        while after.weekday() > 4:
            after += timedelta(1)
        if not units or after.month != day.month:
            held_now = {s: x for s in weights if (x := close(s, day)) is not None}
            whole = sum(weights[s] for s in held_now)
            units = {s: value * weights[s] / whole / x for s, x in held_now.items()}
        before = day
    assert before == date.fromordinal(int(days[-1]))
    assert "YOUNG" in units
