"""The goals' engine (RM10, ADR 0244) against a scalar golden model written from the module's
docstring, against closed forms, and by its properties."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger import goals as g
from app.ledger import tax
from app.ledger.stress import Column, Portfolio
from app.planner.inflation import CpiPath

TODAY = date(2026, 11, 20)
TAXES = g.Taxes(0.25, set_off=True, income=None, year=2026)
N = 84


def past(rng: np.random.Generator, *, still: bool = False) -> g.Months:
    k = 0.0 if still else 1.0
    return g.Months(
        g.month_of(date(2019, 11, 1)),
        np.exp(k * rng.normal(0.0, 0.025, N)),
        np.exp(k * rng.normal(0.002, 0.003, N)),
    )


def growth(rng: np.random.Generator, mean: float = 0.008, sd: float = 0.04) -> np.ndarray:
    return np.exp(rng.normal(mean, sd, N))


def linked_stock(rng: np.random.Generator) -> g.Stock:
    """Its first two rows' cost linked to the CPI (ES7), the third in dollars."""
    link = (np.array([3.8, 3.2, np.nan]), np.array([1.12, 1.03, 1.0]))
    return replace(stock(rng), link=link)


def stock(rng: np.random.Generator) -> g.Stock:
    return g.Stock(
        units=np.array([10.0, 5.0, 8.0]),
        paid=np.array([0.0, 50.0, 0.0]),
        reference=np.array([80.0, 70.0, np.inf]),
        capital_from=np.array([d.toordinal() for d in (TODAY, date(2027, 6, 1), date.max)]),
        price=100.0,
        rate=3.5,
        growth=growth(rng, 0.02, 0.09),
        dollar=True,
        work_rate=0.5,
    )


def pots(rng: np.random.Generator) -> list[g.Pot]:
    return [
        g.Pot(60_000, 40_000, 42_000, growth(rng), dollars=0.7, share=0.6),
        g.Pot(25_000, 30_000, 29_000, growth(rng, 0.001), share=0.25),
        g.Pot(15_000, 1, 1, growth(rng), exempt=True, kept=0.98, share=0.15),
    ]


# The golden model: one world, one month and one lot at a time


def _taxable(p: float, c: float, i: float) -> float:
    if p >= c:
        return max(p - c - max(i - c, 0.0), 0.0)
    return min(p - c - min(i - c, 0.0), 0.0)


def scalar(
    goal: g.Goal,
    accounts: list[g.Pot],
    shares: list[g.Stock],
    past: g.Months,
    taxes: g.Taxes,
    shift: float,
    world: int,
    deposit: float,
) -> float:
    """What the world has on the day, by the docstring's words."""
    months = g.months_until(TODAY, goal.day)
    rng = np.random.default_rng((g.SEED, world))
    starts = rng.integers(0, N, math.ceil(months / g.BLOCK))
    order = [(int(s) + k) % N for s in starts for k in range(g.BLOCK)][:months]
    values = [p.value for p in accounts]
    costs = [p.cost for p in accounts]
    indexed = [p.indexed for p in accounts]
    prices = [s.price for s in shares]
    level = dollar = 1.0
    for j in order:
        level *= past.cpi[j]
        dollar *= past.dollar[j]
        prices = [q * s.growth[j] * math.exp(shift) for q, s in zip(prices, shares, strict=True)]
        for a, p in enumerate(accounts):
            by = p.dollars * past.dollar[j] + (1 - p.dollars) * past.cpi[j]
            put = deposit * p.share * p.kept * (level if goal.linked else 1.0)
            values[a] = values[a] * p.growth[j] * math.exp(shift) + put
            costs[a] += put
            indexed[a] = indexed[a] * (by if taxes.indexed else 1.0) + put
    gains = losses = work = capital = 0.0
    for a, p in enumerate(accounts):
        r = 0.0 if p.exempt else _taxable(values[a], costs[a], indexed[a])
        gains, losses = gains + max(r, 0.0), losses + min(r, 0.0)
    held = 0.0
    for q, s in zip(prices, shares, strict=True):
        x = s.rate * (dollar if s.dollar else 1.0)
        then, rise = s.link or (np.full(3, np.nan), np.ones(3))
        for n, paid, reference, since, x0, c in zip(
            s.units, s.paid, s.reference, s.capital_from, then, rise, strict=True
        ):
            gain, benefit = (q - paid) * x, max(reference - paid, 0.0) * x
            if not math.isnan(x0):
                gain = _taxable(q * x, paid * x0, paid * x0 * c * level)
                benefit = max(reference - paid, 0.0) * x0 * c * level
            w = max(gain, 0.0)
            if goal.day.toordinal() >= since:
                w = min(w, benefit)
            held += n * q * x
            work += n * w
            capital += n * (gain - w)
    net = gains + (losses if taxes.set_off else 0.0)
    ours = max(max(capital, 0.0) + min(net, 0.0), 0.0)  # section 102's, less an unused loss
    pool = max(net, 0.0)
    owed = taxes.gains_rate * pool + 0.25 * ours + (shares[0].work_rate * work if shares else 0.0)
    if taxes.income is not None:
        owed += tax.surtax(taxes.income + work / level, (pool + ours) / level, taxes.year) * level
    left = sum(values) + held - owed
    return left / level if goal.linked else left


@pytest.mark.parametrize("linked", [True, False])
@pytest.mark.parametrize(
    "taxes",
    [
        TAXES,
        replace(TAXES, income=700_000.0),
        replace(TAXES, set_off=False, indexed=False, income=300_000.0),
        replace(TAXES, gains_rate=0.3),
    ],
)
@pytest.mark.parametrize("day", [date(2026, 12, 20), date(2031, 6, 1), date(2041, 1, 1)])
@pytest.mark.parametrize("shares_of", [stock, linked_stock])
def test_every_world_is_the_scalar_models(
    linked: bool, taxes: g.Taxes, day: date, shares_of: Callable[[np.random.Generator], g.Stock]
) -> None:
    rng = np.random.default_rng(7)
    months, accounts, shares = past(rng), pots(rng), [shares_of(rng)]
    goal = g.Goal(1, "Home", day, 400_000, linked, deposit=1_500)
    h = g.months_until(TODAY, day)
    index = g.drawn(N, g.BLOCK, h, 25, g.SEED)
    for shift in (0.0, -0.004):
        e = g.ends(
            accounts, shares, months, index, shift, day, linked=linked, indexed=taxes.indexed
        )
        got = e.left(goal.deposit, taxes, linked=linked)
        want = [
            scalar(goal, accounts, shares, months, taxes, shift, w, goal.deposit) for w in range(25)
        ]
        np.testing.assert_allclose(got, want, rtol=1e-9, atol=1e-6)


def outlook(
    goal: g.Goal,
    accounts: list[g.Pot],
    months: g.Months,
    shares: list[g.Stock] | None = None,
    taxes: g.Taxes = TAXES,
    index: np.ndarray | None = None,
    worlds: int = 200,
) -> g.Outlook:
    return g.outlook(drawn(goal, accounts, months, shares, taxes, index, worlds), wanted=0.8)


def drawn(
    goal: g.Goal,
    accounts: list[g.Pot],
    months: g.Months,
    shares: list[g.Stock] | None = None,
    taxes: g.Taxes = TAXES,
    index: np.ndarray | None = None,
    worlds: int = 200,
) -> g.Drawn:
    got = g.draw(
        goal,
        TODAY,
        accounts,
        shares or [],
        np.ones(N) if index is None else index,
        months,
        taxes,
        cautious=0.03,
        worlds=worlds,
    )
    assert isinstance(got, g.Drawn), got
    return got


@pytest.mark.parametrize("linked", [True, False])
def test_the_way_is_the_scalar_models_sold_on_each_day(linked: bool) -> None:
    """Each point is the tenth, the middle and the ninth tenth of the golden model's worlds, as if
    its day were the goal's; the last one is the odds' own."""
    rng = np.random.default_rng(11)
    months, accounts, shares = past(rng), pots(rng), [stock(rng)]
    taxes = replace(TAXES, income=650_000.0)
    goal = g.Goal(1, "Home", date(2030, 2, 10), 400_000, linked, deposit=1_500)
    w = drawn(goal, accounts, months, shares, taxes, growth(rng, 0.006), worlds=25)
    odds = g.outlook(w, wanted=0.8)
    assert odds.cautious.low < odds.history.low
    for cautious, end in ((False, odds.history), (True, odds.cautious)):
        got = g.path(w, cautious=cautious)
        assert (got.days[0], got.days[-1]) == (TODAY, goal.day)
        assert got.days == sorted(set(got.days))
        assert len(got.days) == g.POINTS + 1
        assert (got.low[-1], got.median[-1], got.high[-1]) == (end.low, end.median, end.high)
        assert got.low[0] == got.high[0]  # sold today, every world is the same
        for i, day in enumerate(got.days):
            then = replace(goal, day=day)
            shift = w.shift if cautious else 0.0
            left = [
                scalar(then, accounts, list(w.stocks), months, taxes, shift, k, goal.deposit)
                for k in range(25)
            ]
            want = np.quantile(left, (0.1, 0.5, 0.9))
            np.testing.assert_allclose((got.low[i], got.median[i], got.high[i]), want, rtol=1e-9)


def test_a_near_goals_way_has_a_point_a_month() -> None:
    rng = np.random.default_rng(12)
    goal = g.Goal(1, "x", date(2027, 1, 25), 1)
    got = g.path(drawn(goal, pots(rng), past(rng)), cautious=False)
    assert got.days == [TODAY, date(2026, 12, 20), date(2027, 1, 25)]
    # Less than a month ahead: today, and the day itself.
    near = g.path(drawn(replace(goal, day=date(2026, 12, 1)), pots(rng), past(rng)), cautious=False)
    assert near.days == [TODAY, date(2026, 12, 1)]
    assert near.low[0] == near.high[1]


def test_with_no_swings_the_deposit_is_the_annuitys() -> None:
    """Every month the same: the odds are 0 or 1 and the deposit is the closed form's."""
    months = past(np.random.default_rng(1), still=True)
    r = 1.004
    pot = g.Pot(100_000, 100_000, 100_000, np.full(N, r), exempt=True)
    goal = g.Goal(1, "x", date(2036, 11, 20), 500_000)
    n = 120
    need = (500_000 - 100_000 * r**n) * (r - 1) / (r**n - 1)
    got = outlook(goal, [pot], months).history
    assert got.deposit == math.ceil(need)
    assert got.reached == 0
    assert got.low == pytest.approx(100_000 * r**n, rel=1e-12)
    assert got.low == pytest.approx(got.high, rel=1e-12)
    assert outlook(replace(goal, deposit=math.ceil(need)), [pot], months).history.reached == 1


@pytest.mark.parametrize("linked", [True, False])
def test_the_deposit_needed_is_the_least_that_is_enough(linked: bool) -> None:
    rng = np.random.default_rng(3)
    months, accounts, shares = past(rng), pots(rng), [stock(rng)]
    goal = g.Goal(1, "x", date(2034, 11, 20), 700_000, linked)
    taxes = replace(TAXES, income=650_000.0)
    index = growth(rng, 0.006)
    first = outlook(goal, accounts, months, shares, taxes, index)
    for which in ("history", "cautious"):
        need = getattr(first, which).deposit
        assert need > 0
        for deposit, enough in ((need, True), (need - 1.02, False)):
            got = outlook(replace(goal, deposit=deposit), accounts, months, shares, taxes, index)
            assert (getattr(got, which).reached >= 0.8) is enough


def test_a_goal_already_reached_needs_nothing() -> None:
    rng = np.random.default_rng(4)
    goal = g.Goal(1, "x", date(2028, 1, 1), 1_000)
    got = outlook(goal, pots(rng), past(rng))
    assert (got.history.reached, got.history.deposit) == (1, 0)
    # The goal's day is less than a month ahead: nothing can be put in.
    near = outlook(replace(goal, day=date(2026, 12, 1)), pots(rng), past(rng))
    assert (near.months, near.history.deposit) == (0, None)
    assert near.history.low == near.history.high


def test_the_cautious_mean_is_the_users_and_never_a_higher_one() -> None:
    rng = np.random.default_rng(5)
    months = past(rng)
    goal = g.Goal(1, "x", date(2036, 11, 20), 300_000)
    good = outlook(goal, [g.Pot(100_000, 1e5, 1e5, growth(rng, 0.015))], months)
    assert good.real > 0.03
    assert good.cautious_real == pytest.approx(0.03, rel=1e-12)
    assert good.cautious.reached < good.history.reached
    bad = outlook(goal, [g.Pot(100_000, 1e5, 1e5, growth(rng, -0.01))], months)
    assert bad.real < 0.03
    assert bad.cautious_real == bad.real
    assert bad.cautious == bad.history


def test_an_employer_that_won_is_not_taken_to_go_on() -> None:
    """Its mean expected growth is the index's, in shekels, and its swings are its own."""
    rng = np.random.default_rng(6)
    months, shares, index = past(rng), stock(rng), growth(rng, 0.006)
    got = outlook(g.Goal(1, "x", date(2030, 1, 1), 1), [], months, [shares], index=index)
    logs = np.log(shares.growth * months.dollar)
    mean = np.log(index).mean() + np.log(index).var() / 2 - logs.var() / 2
    assert got.real == pytest.approx(math.expm1(12 * (mean - np.log(months.cpi).mean())), rel=1e-9)
    assert got.history.deposit is None  # no account to put it in


def test_what_has_no_outlook_says_why() -> None:
    rng = np.random.default_rng(8)
    months, pot = past(rng), pots(rng)[0]

    def why(goal: g.Goal, accounts: list[g.Pot], m: g.Months = months) -> str:
        got = g.draw(goal, TODAY, accounts, [], np.ones(N), m, TAXES, cautious=0.03)
        assert isinstance(got, str)
        return got

    goal = g.Goal(1, "x", date(2030, 1, 1), 1)
    assert "has come" in why(replace(goal, day=TODAY), [pot])
    assert "No account" in why(goal, [])
    young = g.Months(months.first, months.dollar[:59], months.cpi[:59])
    assert "Only 59 whole months" in why(goal, [pot], young)
    owes = replace(pot, growth=np.where(np.arange(N) == 3, -0.1, pot.growth))
    assert "owes" in why(goal, [owes])


@given(
    deposit=st.floats(0, 20_000),
    more=st.floats(0, 20_000),
    income=st.none() | st.floats(0, 2_000_000),
    set_off=st.booleans(),
    linked=st.booleans(),
)
def test_a_larger_deposit_never_leaves_less(
    deposit: float, more: float, income: float | None, set_off: bool, linked: bool
) -> None:
    """The bisection stands on it."""
    rng = np.random.default_rng(9)
    months, accounts = past(rng), pots(rng)
    taxes = replace(TAXES, income=income, set_off=set_off)
    index = g.drawn(N, g.BLOCK, 100, 20, g.SEED)
    day = date(2035, 1, 1)
    e = g.ends(accounts, [stock(rng)], months, index, 0.0, day, linked=linked, indexed=True)
    a, b = (e.left(d, taxes, linked=linked) for d in (deposit, deposit + more))
    assert (b >= a - 1e-6).all()


@pytest.mark.parametrize("months", [3, 12, 100])
def test_every_month_of_the_past_is_as_likely(months: int) -> None:
    """The first and the newest months too, and for a goal less than a year ahead (RM11's review:
    blocks that could not pass the end drew them less, and the worlds' average was not the one the
    screen shows)."""
    seen = np.bincount(g.drawn(N, g.BLOCK, months, 4000, g.SEED).ravel(), minlength=N)
    each = 4000 * months / N
    # A month is in a world's blocks about as a Poisson count: 5 of its deviations.
    assert np.abs(seen - each).max() < 5 * math.sqrt(each)


def test_the_worlds_grow_on_average_as_the_screen_says() -> None:
    """A past that ends in a boom: history's average and the cautious one are the worlds' own."""
    rng = np.random.default_rng(3)
    months = past(rng)
    boom = np.exp(np.where(np.arange(N) >= N - 12, 0.05, -0.002))
    goal = g.Goal(1, "Home", date(2036, 11, 20), 1.0, linked=True)
    w = drawn(goal, [g.Pot(1.0, 0.0, 0.0, boom, exempt=True)], months, worlds=2000)
    real = np.log(boom / months.cpi)[w.index].mean()
    assert 12 * real == pytest.approx(12 * w.mean, abs=0.004)
    assert 12 * (real + w.shift) == pytest.approx(math.log(1.03), abs=0.004)


def test_a_world_does_not_depend_on_how_many_there_are() -> None:
    np.testing.assert_array_equal(g.drawn(N, 12, 50, 5, g.SEED), g.drawn(N, 12, 50, 9, g.SEED)[:5])


@given(income=st.floats(0, 3_000_000), capital=st.floats(0, 5_000_000))
def test_the_surtax_is_the_ledgers(income: float, capital: float) -> None:
    got = g.surtax(np.array([capital]), np.array([income]), 2026)[0]
    assert got == pytest.approx(tax.surtax(income, capital, 2026), abs=1e-6)


# The past


def test_whole_months() -> None:
    assert g.months_until(date(2026, 1, 31), date(2026, 2, 28)) == 1
    assert g.months_until(date(2026, 11, 20), date(2027, 11, 19)) == 11
    assert g.months_until(date(2026, 11, 20), date(2027, 11, 20)) == 12
    assert g.months_until(date(2026, 11, 20), date(2026, 11, 21)) == 0


def _grid(first: date, last: date) -> np.ndarray:
    days = np.arange(first.toordinal(), last.toordinal() + 1)
    return days[days % 7 % 6 != 0]


def test_a_mix_is_restored_every_month_and_pays_its_fee() -> None:
    grid = _grid(date(2025, 1, 1), date(2025, 3, 31))
    month = np.array([date.fromordinal(int(d)).month for d in grid])
    last = np.array([m != n for m, n in zip(month, [*month[1:], 0], strict=True)])
    dollar = np.where(last & (month == 2), 1.1, 1.0)
    us = np.where(last, 1.02, 1.0)
    young = np.where(month == 1, np.nan, np.where(last, 0.9, 1.0))
    p = Portfolio(
        grid,
        dollar,
        None,
        riskless=20.0,
        columns=[
            Column("US", 50.0, us, 1.0, 1.0, ()),
            Column("Half hedged", 20.0, young, 0.5, 0.5, ()),
        ],
    )
    p.excluded.append(("Fund", 10.0, "A fund with no basket"))
    first, got = g.mix_growth(p, fee=0.012)
    kept = 0.988 ** (1 / 12)
    want = [
        math.nan,
        kept * (30 + 50 * 1.02 * 1.1 + 20 * 0.9 * 1.05) / 100,
        kept * (30 + 50 * 1.02 + 20 * 0.9) / 100,
    ]
    assert first == g.month_of(date(2025, 1, 1))
    np.testing.assert_allclose(got, want, rtol=1e-12)
    # An empty account: what is put in it stays as it is.
    np.testing.assert_array_equal(g.mix_growth(Portfolio(grid, dollar, None, 0.0, []))[1], 1)


def test_the_months_that_are_whole_start_after_the_last_hole() -> None:
    first = g.month_of(date(1999, 11, 1))
    ones = np.ones(400)
    assert g.whole(first, date(2010, 5, 20), [ones]) == slice(2, 126)  # 2000-01 to 2010-04
    hole = ones.copy()
    hole[50] = np.nan
    late = ones.copy()
    late[120:] = np.nan
    assert g.whole(first, date(2010, 5, 20), [ones, hole, late]) == slice(51, 120)
    assert g.whole(first, date(2010, 5, 20), [ones * np.nan]) == slice(0, 0)


def test_the_cpis_growth_is_of_the_calendar_month() -> None:
    days = [date(2025, m, 1).toordinal() - date(1970, 1, 1).toordinal() for m in (1, 2, 3)]
    cpi = CpiPath(np.array(days), np.array([100.0, 101.0, 100.5]))
    got = g.cpi_growth(cpi, g.month_of(date(2024, 12, 1)), 4)
    np.testing.assert_allclose(got, [np.nan, 1.01, 100.5 / 101, np.nan])
