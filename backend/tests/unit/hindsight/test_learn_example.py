"""The worked example of the learn page (docs/indicators/hindsight.md, MX10), pinned twice as the
other pages' are: by hand, as the page does it, and by the search, the day-by-day account and the
ways that know nothing."""

from __future__ import annotations

from datetime import date
from math import comb

import numpy as np
import pytest

from app.hindsight.compare import ladder
from app.hindsight.known import below, find_ways
from app.hindsight.repeat import luck
from app.hindsight.replay import replay
from app.hindsight.search import search
from app.hindsight.spec import CASH, Plan, Rhythm
from app.hindsight.summary import summarise
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, TaxBase, Taxes
from tests.unit.planner.test_learn_examples import pct, shows

DATES = [date(2023, 1, 2), date(2024, 1, 2), date(2025, 1, 2)]
AT = [day_number(d) for d in DATES]
PRICES = {"A": (100.0, 120.0, 138.0), "B": (100.0, 90.0, 104.0)}
EVERY_DAY = np.arange(day_number(add_months(DATES[0], -13)), AT[-1] + 1, dtype=np.int64)
#: 100 to 103 to 105, and flat before the plan as the stocks are.
CPI = CpiPath(EVERY_DAY, np.interp(EVERY_DAY, AT, [100.0, 103.0, 105.0]))


def stock(name: str) -> AssetData:
    """A bar on every day but the first of January, between the page's prices."""
    days = np.array([d for d in EVERY_DAY.tolist() if d + 1 not in AT], dtype=np.int64)
    close = np.interp(days, AT, PRICES[name])
    ones = np.ones(len(days))
    return AssetData(name, 1.0, days, close, close, close, close, ones, ones)


def plan(gains: float = 0.25, base: TaxBase = TaxBase.NOMINAL) -> Plan:
    return Plan(
        [stock("A"), stock("B")], [Deposit(d, 10_000.0) for d in DATES[:2]], DATES[2],
        buy=Rhythm(12), switch=Rhythm(12), fees=Fees(), taxes=Taxes(gains=gains, base=base),
    )  # fmt: skip


def by_hand(tax: float, cpi: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> tuple[float, bool]:
    """The page's recursion, and whether the first deposit switches."""

    def leg(name: str, i: int, j: int) -> float:
        grown = PRICES[name][j] / PRICES[name][i]
        return grown - tax * max(grown - cpi[j] / cpi[i], 0.0)

    second = max(1.0, *(leg(s, 1, 2) for s in PRICES))
    keep = max(1.0, *(leg(s, 0, 2) for s in PRICES))
    switch = max(leg(s, 0, 1) for s in PRICES) * second
    return 10_000.0 * (max(keep, switch) + second), switch > keep


@pytest.mark.parametrize(
    ("tax", "base", "cpi", "switches", "printed"),
    [
        (0.25, TaxBase.NOMINAL, (1.0, 1.0, 1.0), False, "24{,}016.67"),
        (0.0, TaxBase.NOMINAL, (1.0, 1.0, 1.0), True, "₪25,422.22"),
        (0.25, TaxBase.REAL, (100.0, 103.0, 105.0), True, "₪24,196.82"),
    ],
)
def test_the_search_and_the_account_are_the_pages_recursion(
    tax: float,
    base: TaxBase,
    cpi: tuple[float, float, float],
    switches: bool,
    printed: str,
) -> None:
    hand, switched = by_hand(tax, cpi)
    asked = plan(tax, base)
    found = search(asked, CPI, lambda _: None)
    assert found.exact
    assert found.final == pytest.approx(hand)
    assert replay(asked, found.orders, CPI).final == pytest.approx(hand)
    first = [h.asset for h in found.holdings if h.bought == AT[0]]
    assert first == [0]
    assert switched is switches is any(h.sold == AT[1] for h in found.holdings)
    assert printed.replace("{,}", ",").removeprefix("₪") == f"{hand:,.2f}"
    shows("hindsight", printed)


def test_the_legs_and_what_is_left() -> None:
    asked = plan()
    done = replay(asked, search(asked, CPI, lambda _: None).orders, CPI)
    rows = {row.key: row.done.final for row in ladder(asked, CPI, lambda _: None)}
    yearly = summarise(done, CPI).yearly
    assert yearly is not None
    second = 104 / 90 - 0.25 * (104 / 90 - 1)
    shows(
        "hindsight",
        "$1.15 - 0.25 \\times 0.15 = 1.1125$",
        f"= {second:.4f}$",
        f"1.15 \\times 1.1167 = {1.15 * second:.4f}",
        f"$1.2 \\times 1.1556 = {1.2 * 104 / 90:.4f}$",
        f"**₪{done.final - 20_000:,.2f}**",
        f"**{pct(yearly)}** a year",
        f"₪{rows['equal']:,.2f}, and the better of the two stocks alone ₪{rows['one_stock']:,.2f}",
    )


def test_the_ways_that_know_nothing() -> None:
    found = find_ways(plan(), CPI, 12, cash=True, tick=lambda _: None)
    assert (len(found.routes), found.every) == (3 * 3, True)
    assert [x.asset for x in found.winners] == [CASH, 0]
    assert [x.asset for x in found.losers] == [CASH, 1]
    beaten = below(found.routes, found.winner.measured)
    assert found.winner.done.final == pytest.approx(20_000 * 1.1125)
    shows(
        "hindsight",
        f"**₪{found.winner.done.final:,.2f}**. It beat {round(9 * beaten)} of the 9 routes "
        f"(**{pct(beaten)}**)",
        f"leaves ₪{found.loser.done.final:,.2f}",
    )


def test_the_chance_of_a_winner_again_and_the_count_of_routes() -> None:
    chance = sum(comb(10, k) * 0.2**k * 0.8 ** (10 - k) for k in range(4, 11))
    assert luck([1] * 4 + [2] * 6, [5] * 10).firsts_chance == pytest.approx(chance)
    assert len(str(11**40)) == 42
    shows("hindsight", f"**{pct(chance)}**", "42 digits", f"{10 * 40 * 41 // 2:,} legs")
