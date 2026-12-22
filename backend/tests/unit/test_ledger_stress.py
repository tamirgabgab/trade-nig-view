"""RM5's stress engine (ADR 0232) against a scalar-loop golden model, hand vectors and properties.

The golden model rebuilds each path day by day from the closes (a dictionary, no array), plays the
window by adding shekels, and solves the shock's normal equations with plain sums.
"""

from __future__ import annotations

import itertools
import math
import random
from collections.abc import Callable
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as hst

from app.ledger import stress as st
from app.ledger.allocation import CASH, Position, groups_of
from app.ledger.book import Currency
from app.ledger.performance import PriceOf, Prices
from app.models.symbols import SymbolInfo

END = date(2025, 6, 13)
Closes = dict[date, float]


def weekdays(first: date, last: date) -> list[date]:
    days = [first + timedelta(k) for k in range((last - first).days + 1)]
    return [d for d in days if d.weekday() < 5]


def walk(seed: int, first: date, sd: float = 0.01, start: float = 100.0) -> Closes:
    rng = random.Random(seed)
    out: Closes = {}
    level = start
    for d in weekdays(first, END):
        level *= math.exp(rng.gauss(0.0002, sd))
        out[d] = level
    return out


def prices(closes: Closes, currency: Currency = "USD") -> Prices:
    v = np.array(list(closes.values()))
    return Prices(np.array([d.toordinal() for d in closes]), v, v, currency)


def held(symbol: str, value: float, currency: Currency = "USD") -> Position:
    groups = groups_of(symbol, None, ((currency, 1.0),), "A")
    return Position(1, symbol, currency, value, groups, tradable=True)


def cash(value: float, currency: Currency) -> Position:
    return Position(1, None, currency, value, groups_of(CASH, None, ((currency, 1.0),), "A"))


def none(_symbol: str, _currency: Currency) -> list[st.StandIn]:
    return []


def always(*chain: st.StandIn) -> Callable[[str, Currency], list[st.StandIn]]:
    return lambda symbol, _currency: [s for s in chain if s.symbol != symbol]


def table(**series: Prices) -> PriceOf:
    return series.get


SPY = walk(1, date(1999, 1, 4))
RATE = walk(2, date(1999, 1, 4), sd=0.004, start=4.0)
FX = prices(RATE, "ILS")


# The golden model


def carried(closes: Closes, day: date) -> float | None:
    for back in range(30):
        got = closes.get(day - timedelta(back))
        if got is not None:
            return got
    return None


def golden_factor(chain: list[tuple[Closes, float]], day: date, before: date) -> float | None:
    """The day's factor from the first series with a close before it, at its beta."""
    for closes, beta in chain:
        a, b = carried(closes, before), carried(closes, day)
        if a is not None and b is not None:
            return 1 + beta * (b / a - 1)
    return None


def golden_play(
    items: list[tuple[float, float, list[tuple[Closes, float]]]], idle: float, a: date, b: date
) -> tuple[float, float]:
    """(the change, the deepest fall) of (shekels, k, chain) items and idle shekels."""
    days = [d for d in weekdays(a - timedelta(7), b) if d <= b]
    first = max(k for k, d in enumerate(days) if d <= a)
    worth = [v for v, _, _ in items]
    top = start = idle + sum(worth)
    low = 0.0
    total = start
    for before, day in zip(days[first:], days[first + 1 :], strict=False):
        x = golden_factor([(RATE, 1.0)], day, before)
        assert x is not None
        for n, (_, k, chain) in enumerate(items):
            g = golden_factor(chain, day, before)
            assert g is not None
            worth[n] *= g * (1 + k * (x - 1))
        total = idle + sum(worth)
        top = max(top, total)
        low = min(low, total / top - 1)
    return total / start - 1, low


def months_of(factors: list[float | None]) -> list[float | None]:
    out: list[float | None] = []
    for n in range(len(factors)):
        window = factors[max(0, n - st.MONTH + 1) : n + 1]
        full = len(window) == st.MONTH and None not in window
        out.append(math.prod(f or 0.0 for f in window) - 1 if full else None)
    return out[-st.YEARS * st.YEAR :]


def golden_expected(
    y: list[float], a: list[float], b: list[float] | None, at: list[float]
) -> float:
    """The mean of ``y`` given one factor or two, by Cramer's rule."""
    n = len(y)
    my, ma = sum(y) / n, sum(a) / n
    say = sum((u - my) * (v - ma) for u, v in zip(y, a, strict=True))
    saa = sum((v - ma) ** 2 for v in a)
    if b is None:
        return my + say / saa * (at[0] - ma)
    mb = sum(b) / n
    sby = sum((u - my) * (v - mb) for u, v in zip(y, b, strict=True))
    sbb = sum((v - mb) ** 2 for v in b)
    sab = sum((u - ma) * (v - mb) for u, v in zip(a, b, strict=True))
    det = saa * sbb - sab**2
    pa, pb = (say * sbb - sby * sab) / det, (sby * saa - say * sab) / det
    return my + pa * (at[0] - ma) + pb * (at[1] - mb)


def test_an_episode_is_the_golden_models() -> None:
    """A dollar share with its own prices, a young one on SPY at a beta, a shekel fund of the
    S&P 500 from 2015, a shekel share, dollar and shekel cash."""
    old, young = walk(3, date(1999, 1, 4)), walk(4, date(2012, 3, 1), sd=0.02)
    fund, share = walk(5, date(2015, 6, 1)), walk(6, date(1999, 1, 4), sd=0.013)
    price_of = table(
        SPY=prices(SPY),
        OLD=prices(old),
        YOUNG=prices(young),
        FUND=prices(fund, "ILS"),
        SHARE=prices(share, "ILS"),
    )
    chain = {
        "YOUNG": [st.StandIn("SPY", "beta")],
        "FUND": [st.StandIn("SPY", "asis"), st.StandIn("SPY", "beta")],
    }
    p = st.portfolio(
        [
            held("OLD", 100_000),
            held("YOUNG", 50_000),
            held("FUND", 70_000, "ILS"),
            held("SHARE", 30_000, "ILS"),
            cash(20_000, "USD"),
            cash(40_000, "ILS"),
        ],
        price_of,
        FX,
        lambda s, _c: chain.get(s, []),
        END,
    )
    assert p.excluded == []
    beta = next(c for c in p.columns if c.name == "YOUNG").parts[1].beta
    assert beta is not None
    one = dict.fromkeys(SPY, 1.0)
    shekels = {d: v * RATE[d] for d, v in SPY.items()}
    items = [
        (100_000.0, 1.0, [(old, 1.0)]),
        (50_000.0, 1.0, [(young, 1.0), (SPY, beta)]),
        (70_000.0, 0.0, [(fund, 1.0), (shekels, 1.0)]),
        (30_000.0, 0.0, [(share, 1.0)]),
        (20_000.0, 1.0, [(one, 1.0)]),
    ]
    # Before the young ones, across the fund's first day, and with everything's own prices.
    for a, b in (
        st.bounds(date(2007, 10, 1), 17),
        (date(2015, 1, 1), date(2016, 7, 9)),
        st.bounds(date(2022, 1, 1), 9),
    ):
        got = st.play(p, a, b)
        assert got is not None
        change, low = golden_play(items, 40_000.0, a, b)
        assert got.change == pytest.approx(change, rel=1e-9, abs=1e-12)
        assert got.low == pytest.approx(low, rel=1e-9, abs=1e-12)
        assert got.covered == pytest.approx(310_000)
        # The lines and the idle cash add up to the whole.
        assert sum(x.value * x.change for x in got.lines) == pytest.approx(change * 310_000)
    crisis = st.play(p, *st.bounds(date(2007, 10, 1), 17))
    assert crisis is not None
    assert crisis.stood_in == pytest.approx(120_000)
    assert {x.name: [s.symbol for s in x.stand_ins] for x in crisis.lines if x.stand_ins} == {
        "YOUNG": ["SPY"],
        "FUND": ["SPY"],
    }


@pytest.mark.parametrize("worst", [False, True])
@pytest.mark.parametrize(
    ("spy", "usd", "together"),
    [(-0.2, None, True), (-0.2, None, False), (None, -0.1, True), (-0.2, 0.05, True)],
)
def test_a_shock_is_the_golden_models(
    spy: float | None, usd: float | None, together: bool, worst: bool
) -> None:
    """A shekel share and a dollar one that lean on SPY and on the dollar."""
    rng = random.Random(9)
    lean: Closes = {}
    level = 50.0
    days = list(SPY)
    for before, day in itertools.pairwise(days):
        level *= (
            1
            + 1.3 * (SPY[day] / SPY[before] - 1)
            - 0.4 * (RATE[day] / RATE[before] - 1)
            + rng.gauss(0, 0.004)
        )
        lean[day] = level
    p = st.portfolio(
        [held("LEAN", 60_000, "ILS"), held("DOLLARS", 40_000), cash(50_000, "ILS")],
        table(SPY=prices(SPY), LEAN=prices(lean, "ILS"), DOLLARS=prices(lean)),
        FX,
        none,
        END,
    )
    got = st.shock(p, spy, usd, together=together, worst=worst)
    assert got is not None
    grid = weekdays(date(1999, 1, 4), END)
    s, x, y = (
        months_of([None, *(c[b] / c[a] if a in c else None for a, b in itertools.pairwise(grid))])
        for c in (SPY, RATE, lean)
    )
    rows = [
        (u, v, w)
        for u, v, w in zip(s, x, y, strict=True)
        if u is not None and v is not None and w is not None
    ]
    if worst:
        cut = float(np.quantile([r[0] for r in rows], st.WORST))
        rows = [r for r in rows if r[0] <= cut]
    a, b, own = ([r[k] for r in rows] for k in range(3))
    if spy is not None and usd is None and together:
        at, move = [spy], golden_expected(b, a, None, [spy])
        month = golden_expected(own, a, None, at)
    elif usd is not None and spy is None:
        move = usd
        month = golden_expected(own, b, None, [usd])
    else:
        move = usd or 0.0
        month = golden_expected(own, a, b, [spy or 0.0, move])
    assert got.dollar == pytest.approx(move, rel=1e-9, abs=1e-12)
    want = {"LEAN": month, "DOLLARS": (1 + month) * (1 + move) - 1}
    assert {q.name: q.change for q in got.lines} == pytest.approx(want, rel=1e-9, abs=1e-12)
    total = (60_000 * want["LEAN"] + 40_000 * want["DOLLARS"]) / 150_000
    assert got.change == pytest.approx(total, rel=1e-9, abs=1e-12)


def test_spy_itself_moves_by_the_shock_exactly() -> None:
    p = st.portfolio([held("SPY", 1_000)], table(SPY=prices(SPY)), FX, none, END)
    alone = st.shock(p, -0.2, None, together=False)
    dollar = st.shock(p, None, -0.1, together=False)
    both = st.shock(p, -0.2, None, together=True)
    assert alone is not None
    assert dollar is not None
    assert both is not None
    assert (alone.spy, alone.dollar) == (-0.2, 0.0)
    assert alone.change == pytest.approx(-0.2)
    assert dollar.change == pytest.approx(-0.1)
    assert both.change == pytest.approx(0.8 * (1 + both.dollar) - 1)
    assert st.shock(p, None, None, together=True) is None


def test_a_security_that_closes_before_new_york_keeps_its_beta() -> None:
    """Tel Aviv: a fund that makes SPY's move a day later. On daily returns its beta is near 0."""
    days = list(SPY)
    late = {b: SPY[a] for a, b in itertools.pairwise(days)}
    p = st.portfolio(
        [held("LATE", 1_000)], table(SPY=prices(SPY), LATE=prices(late)), FX, none, END
    )
    got = st.shock(p, -0.2, None, together=False)
    assert got is not None
    a = np.array([SPY[d] for d in days[1:]])
    b = np.array([late[d] for d in days[1:]])
    daily = np.polyfit(np.diff(a) / a[:-1], np.diff(b) / b[:-1], 1)[0]
    assert abs(daily) < 0.1
    assert got.change == pytest.approx(-0.2, abs=0.012)


def test_the_least_variance_hedge() -> None:
    """Its volatility is the least over a grid of shares, by the months themselves."""
    p = st.portfolio(
        [held("SPY", 60_000), cash(20_000, "USD"), cash(20_000, "ILS")],
        table(SPY=prices(SPY)),
        FX,
        none,
        END,
    )
    whole, each, rows = st.hedges(p)
    assert whole is not None
    assert rows == st.YEARS * st.YEAR
    assert whole.dollars == pytest.approx(0.8)
    s, x = (st.month(g) for g in (p.columns[0].growth, p.dollar))
    r = 0.6 * ((1 + s) * (1 + x) - 1) + 0.2 * x

    def vol(h: float) -> float:
        return float(np.std(r - h * 0.8 * x) * math.sqrt(st.YEAR / st.MONTH))

    assert whole.none == pytest.approx(vol(0))
    assert whole.full == pytest.approx(vol(1))
    assert whole.least == pytest.approx(vol(whole.best))
    assert whole.least <= min(vol(h / 100) for h in range(101)) + 1e-12
    # Parts of the variance: the dollar's and the rest add up to it.
    assert whole.dollar_share == pytest.approx(np.cov(0.8 * x, r, bias=True)[0, 1] / np.var(r))
    assert [h.name for h in each] == ["SPY"]  # dollar cash is no choice between two funds


def test_a_dollar_that_rises_as_the_portfolio_falls_needs_no_hedge() -> None:
    days = list(RATE)
    against = {d: 100 * (RATE[days[0]] / RATE[d]) ** 2 for d in days}
    p = st.portfolio(
        [held("AGAINST", 1_000)], table(SPY=prices(SPY), AGAINST=prices(against)), FX, none, END
    )
    whole, _, _ = st.hedges(p)
    assert whole is not None
    assert whole.best == 0
    assert whole.least == whole.none
    assert whole.dollar_share < 0


def test_what_stands_for_a_holding_best_first() -> None:
    def info(symbol: str, **kw: str) -> SymbolInfo:
        base = {"display": symbol, "name": symbol, "group": "g", "exchange": "NYSE"}
        rest = {"type": "stock", "currency": "USD", "timezone": "America/New_York"}
        return SymbolInfo.model_validate({"symbol": symbol, **base, **rest, **kw})

    def of(symbol: str, currency: Currency = "USD", **kw: str) -> list[tuple[str, str]]:
        known = info(symbol, currency=currency, **kw) if kw or currency == "USD" else None
        return [(s.symbol, s.how) for s in st.suggestions(symbol, known, currency)]

    assert of("AAPL", sector="Information Technology") == [("XLK", "asis"), ("SPY", "beta")]
    assert of("XLK", type="etf", sector="Information Technology") == [("SPY", "beta")]
    assert of("VOO", type="etf") == [("SPY", "asis"), ("SPY", "beta")]
    assert of("SPY", type="etf") == []
    assert of("LUMI.TA", "ILS", sector="Financials") == [("^TA125.TA", "beta"), ("SPY", "beta")]
    assert of("TCH-F76.TA", "ILS", type="etf")[0] == ("SPY", "asis")
    assert of("MTF-F52.TA", "ILS", type="etf")[0] == ("SPY", "hedged")
    assert of("KSM-F74.TA", "ILS", type="etf")[0] == ("^TA125.TA", "asis")
    chain = st.chains({"AAPL": st.StandIn("QQQ", "beta")}, info)
    assert [s.symbol for s in chain("AAPL", "USD")] == ["QQQ", "SPY"]


def test_a_hedged_fund_takes_no_dollar_and_an_open_one_does() -> None:
    """Two shekel funds of the S&P 500 before their first day, and what a hedge takes out."""
    a, b = date(2008, 1, 1), date(2008, 12, 31)
    young = prices(walk(7, date(2020, 1, 1)), "ILS")
    move = SPY[date(2008, 12, 31)] / SPY[a] - 1
    dollar = RATE[date(2008, 12, 31)] / RATE[a]
    hows: tuple[tuple[st.How, float, float], ...] = (
        ("hedged", move, 0.0),
        ("asis", (1 + move) * dollar - 1, 1.0),
    )
    for how, want, carries in hows:
        p = st.portfolio(
            [held("FUND", 1_000, "ILS")],
            table(SPY=prices(SPY), FUND=young),
            FX,
            always(st.StandIn("SPY", how), st.StandIn("SPY", "beta")),
            END,
        )
        got = st.play(p, a, b)
        assert got is not None
        assert got.change == pytest.approx(want)
        assert p.columns[0].dollars == carries


def test_a_share_bought_in_shekels_moves_in_dollars() -> None:
    """As a bank records it: the trade's currency is the shekel, the prices are dollars."""
    price_of = table(SPY=prices(SPY))
    usd = st.portfolio([held("SPY", 1_000)], price_of, FX, none, END)
    ils = st.portfolio([held("SPY", 1_000, "ILS")], price_of, FX, none, END)
    window = st.bounds(date(2022, 1, 1), 9)
    assert st.play(ils, *window) == st.play(usd, *window)
    got = st.shock(ils, None, -0.1, together=False)
    assert got is not None
    assert got.change == pytest.approx(-0.1)
    assert ils.columns[0].dollars == 1


def test_a_stand_in_does_not_make_a_share_dollars() -> None:
    """SPY standing for a Tel Aviv share before 2008 says nothing of the dollar in it today; a
    fund's says what it tracks, and the funds the app knows are as the app knows them."""
    young = walk(7, date(2020, 1, 1))
    price_of = table(
        SPY=prices(SPY), X=prices(young, "ILS"), **{"TCH-F76.TA": prices(young, "ILS")}
    )

    def dollars(symbol: str, how: st.How, stocks: tuple[str, ...] = ()) -> float:
        lines = [held(symbol, 1_000, "ILS")]
        chain = always(st.StandIn("SPY", how))
        return st.portfolio(lines, price_of, FX, chain, END, stocks).columns[0].dollars

    assert dollars("X", "asis") == 1
    assert dollars("X", "asis", ("X",)) == 0
    assert dollars("X", "hedged") == 0
    assert dollars("TCH-F76.TA", "hedged") == 1


def test_nothing_loses_more_than_it_is_worth() -> None:
    """A linear estimate of a deep fall at a high beta goes below -1."""
    days = list(SPY)
    high = {days[0]: 100.0}
    for a, b in itertools.pairwise(days):
        high[b] = high[a] * (1 + 3 * (SPY[b] / SPY[a] - 1))
    p = st.portfolio(
        [held("HIGH", 1_000)], table(SPY=prices(SPY), HIGH=prices(high)), FX, none, END
    )
    got = st.shock(p, -0.6, None, together=False)
    assert got is not None
    assert got.change == -1


def test_why_a_stand_in_cannot_stand() -> None:
    typed = {date(2025, 5, 1): 10.0}
    price_of = table(SPY=prices(SPY), OLD=prices(walk(3, date(2010, 1, 4))), TYPED=prices(typed))

    def why(symbol: str, other: str, how: st.How) -> str | None:
        return st.problem(price_of, symbol, st.StandIn(other, how), END)

    assert why("OLD", "SPY", "beta") is None
    assert why("TYPED", "SPY", "asis") is None
    assert "less than two years" in (why("TYPED", "SPY", "beta") or "")
    assert why("OLD", "TYPED", "asis") == "TYPED has no daily prices"


def test_what_has_no_path_is_left_out_with_the_reason() -> None:
    typed = {date(2024, 1, 1): 10.0, date(2025, 5, 1): 11.0}  # typed prices are not daily
    lines = [
        held("SPY", 1_000),
        held("TYPED", 500, "ILS"),
        held("GONE", 300),
        Position(2, None, "ILS", 900, groups_of("Pension", None, (("ILS", 1.0),), "Pension")),
    ]
    gone = {d: v for d, v in SPY.items() if d < date(2025, 1, 1)}
    price_of = table(SPY=prices(SPY), TYPED=prices(typed, "ILS"), GONE=prices(gone))
    p = st.portfolio(lines, price_of, FX, always(st.StandIn("SPY", "beta")), END)
    why = "No daily prices and no stand-in: choose one"
    assert p.excluded == [
        ("Pension", 900, "A fund with no basket"),
        ("TYPED", 500, why),
        ("GONE", 300, why),
    ]
    # The user's own stand-in brings a typed holding back, as it is.
    p = st.portfolio(lines, price_of, FX, always(st.StandIn("SPY", "hedged")), END)
    assert [c.name for c in p.columns] == ["SPY", "TYPED", "GONE"]
    # Without a dollar rate only what carries no dollar is measured.
    p = st.portfolio([*lines, cash(50, "USD")], price_of, None, none, END)
    assert ("SPY", 1_000, "No dollar rate") in p.excluded
    assert (st.USD_CASH, 50, "No dollar rate") in p.excluded
    assert p.columns == []
    assert st.play(p, date(2020, 1, 1), date(2021, 1, 1)) is None
    assert st.starts(p) is None


def test_old_prices_are_judged_by_spys_last_bar_not_by_the_clock() -> None:
    """The app was offline for a month: what SPY's last bar has, everything has."""
    price_of = table(SPY=prices(SPY), OLD=prices(walk(3, date(1999, 1, 4))))
    lines = [held("SPY", 1_000), held("OLD", 1_000)]
    now = st.portfolio(lines, price_of, FX, none, END)
    later = st.portfolio(lines, price_of, FX, none, END + timedelta(40))
    assert later.excluded == []
    window = st.bounds(date(2022, 1, 1), 9)
    assert st.play(later, *window) == st.play(now, *window)
    assert st.shock(later, -0.2, None, together=True) == st.shock(now, -0.2, None, together=True)


def test_a_hole_in_the_prices_starts_the_history_again() -> None:
    holed = {d: v for d, v in SPY.items() if not date(2010, 3, 1) <= d <= date(2010, 4, 1)}
    p = st.portfolio([held("HOLED", 1_000)], table(HOLED=prices(holed)), FX, none, END)
    assert p.columns[0].parts[0].first == date(2010, 4, 5)
    assert st.starts(p) == date(2010, 4, 2)
    assert st.play(p, date(2010, 1, 1), date(2011, 1, 1)) is None


def test_an_episode_needs_half_of_the_securities() -> None:
    young = walk(8, date(2015, 1, 5))
    price_of = table(SPY=prices(SPY), YOUNG=prices(young))
    window = st.bounds(date(2007, 10, 1), 17)
    for value, computed in ((900, True), (1_100, False)):
        p = st.portfolio(
            [held("SPY", 1_000), held("YOUNG", value), cash(9_000, "ILS")], price_of, FX, none, END
        )
        got = st.play(p, *window)
        assert (got is not None) is computed
        if got is not None:
            assert got.missing == ["YOUNG"]
            assert got.covered == 10_000
    assert st.starts(p) == date(2015, 1, 5)


def test_the_same_symbol_directly_and_through_a_basket_is_one_line() -> None:
    """A basket hedged by half carries half of the dollar's move."""
    member = Position(
        2, "SPY", "USD", 300, groups_of("SPY", None, (("USD", 0.5), ("ILS", 0.5)), "Fund")
    )
    p = st.portfolio([held("SPY", 100), member], table(SPY=prices(SPY)), FX, none, END)
    assert [(c.name, c.k) for c in p.columns] == [("SPY", 1.0), ("SPY", 0.5)]
    got = st.shock(p, -0.2, 0.1, together=True)
    assert got is not None
    (line,) = got.lines
    assert line.value == 400
    assert line.change == pytest.approx((100 * (0.8 * 1.1 - 1) + 300 * (0.8 * 1.05 - 1)) / 400)
    whole, each, _ = st.hedges(p)
    assert whole is not None
    assert whole.dollars == pytest.approx(0.625)
    assert len(each) == 1


@settings(max_examples=25)
@given(
    a=hst.floats(1, 1e6),
    b=hst.floats(1, 1e6),
    idle=hst.floats(0, 1e6),
    start=hst.dates(date(2000, 1, 1), date(2024, 1, 1)),
    length=hst.integers(5, 500),
)
def test_a_portfolio_loses_what_its_parts_lose(
    a: float, b: float, idle: float, start: date, length: int
) -> None:
    """Shekels add up; the deepest fall is never above 0, nor above the end's; the future of the
    window's last day changes nothing."""
    other = walk(3, date(1999, 1, 4))
    price_of = table(SPY=prices(SPY), OTHER=prices(other))
    end = start + timedelta(length)

    def one(*lines: Position, series: PriceOf = price_of) -> st.Played:
        got = st.play(st.portfolio(lines, series, FX, none, END), start, end)
        assert got is not None
        return got

    both = one(held("SPY", a), held("OTHER", b), cash(idle, "ILS"))
    parts = [one(held("SPY", a)), one(held("OTHER", b))]
    assert both.change * both.covered == pytest.approx(
        sum(p.change * p.covered for p in parts), abs=1e-6 * both.covered
    )
    assert -1 < both.low <= min(0.0, both.change)
    later = {d: v * (3 if d > end else 1) for d, v in SPY.items()}
    assert one(held("SPY", a), series=table(SPY=prices(later))) == parts[0]
