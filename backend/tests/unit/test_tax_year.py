"""TX2 (ADR 0310): who takes a year's tax, the gain that adds none, and the room until the surtax:
two years worked out by hand, and what must hold on any year."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.data.issuers import Issuer
from app.ledger.bought_back import AGORA
from app.ledger.tax import Dividend, Income, Sold, Taxed, surtax
from app.ledger.tax_year import free_gain, only, split, surtax_room
from app.planner.capital_gains import LossRules

YEAR = 2026
DAY = date(YEAR, 5, 4)
IL, US = Issuer("share", "IL"), Issuer("share", "US")


def _base(
    *sold: tuple[float, bool], dividends: tuple[Dividend, ...] = (), carried: float = 0.0
) -> Taxed:
    pieces: list[Sold] = [(DAY, value, abroad) for value, abroad in sold]
    return Taxed(pieces, dividends, [], (carried, YEAR) if carried else None, 0.25, 0.25)


def test_a_bank_and_a_broker_abroad_by_hand() -> None:
    """Account 1 withholds: a gain of 10,000 and a loss of 4,000 in Israel, so it takes 25% of
    6,000. Account 2 does not: a loss of 3,000 and a dividend of 1,000 from abroad, 15% withheld
    there, so 100 is owed here. A loss of 500 came into the year.

    Together: the loss from abroad takes the dividend first (its 100 is not owed), 2,000 of it go
    on; 10,000 - 4,000 - 2,000 = 4,000, less the 500: 25% of 3,500."""
    paid = Dividend(DAY, 1000.0, 150.0, 0.10, US, 2, "VT", owed=True, foreign_rate=0.15)
    base = _base((10_000, False), (-4_000, False), (-3_000, True), dividends=(paid,), carried=500)
    y = base.year(YEAR)
    assert y.due == pytest.approx(875)
    got = split(base, [1, 1, 2], {1: True, 2: False}, y)
    assert got.banks == {1: pytest.approx(1500)}
    assert (got.own, got.between) == (pytest.approx(0), pytest.approx(-625))  # 25% of 2,500
    # With nothing at the bank, the broker's dividend is owed, less its own loss.
    alone = only(base, [1, 1, 2], YEAR, lambda a: a == 2).year(YEAR)
    assert (alone.owed, alone.against_dividends, alone.left) == (0, 1000, 2000)


@pytest.mark.parametrize("foreign_first", [False, True])
def test_together_can_cost_more_by_hand(foreign_first: bool) -> None:
    """The bank has a loss of 4,000 and 4,000 of dividends, whose 1,000 of tax it returns. The other
    account has a gain of 6,000, and 5,000 came into the year: 250. Together the year's loss meets
    the gain first (section 92(a)(1)), 2,000 of the 5,000 the rest of it, and no dividend is left
    with a loss: 0, and not 250 less 1,000 (ADR 0312)."""
    paid = Dividend(DAY, 4000.0, 0.0, 0.25, IL, 1, "TEVA.TA")
    base = _base((-4_000, False), (6_000, False), dividends=(paid,), carried=5_000)
    base = replace(base, rules=replace(base.rules, foreign_first=foreign_first))
    y = base.year(YEAR)
    got = split(base, [1, 2], {1: True, 2: False}, y)
    assert (y.due, y.left) == (pytest.approx(0), pytest.approx(3_000))
    assert got.banks == {1: pytest.approx(-1_000)}
    assert (got.own, got.between) == (pytest.approx(250), pytest.approx(750))


def test_the_gain_with_no_tax_is_not_the_unused_loss() -> None:
    """A loss of 1,000 took a dividend of 800 (200 of its tax back) and 200 of it are left, beside
    the 5,000 that came into the year. A gain of 200 is free; the next shekel takes the loss back
    from the dividend, though 5,000 are still unused."""
    paid = Dividend(DAY, 800.0, 200.0, 0.25, IL, 1, "TEVA.TA")
    base = _base((-1_000, False), dividends=(paid,), carried=5_000)
    y = base.year(YEAR)
    assert (y.refund, y.left) == (pytest.approx(200), pytest.approx(5200))
    assert free_gain(base, y, abroad=False) == pytest.approx(200, abs=0.02)
    later = [(DAY, 700.0, False)]
    assert base.added(YEAR, later).tax == pytest.approx(125)
    assert base.added(YEAR, later).left < 0


def test_a_loss_from_abroad_leaves_a_gain_from_abroad_more_room() -> None:
    """A loss of 100 from abroad is spent on a dividend from abroad that returns nothing (25% was
    withheld there), 30 of it: a gain in Israel has 70 left, and one from abroad all the 100."""
    paid = Dividend(DAY, 30.0, 7.5, 0.0, US, 1, "VT", foreign_rate=0.25)
    base = _base((-100, True), dividends=(paid,))
    y = base.year(YEAR)
    assert free_gain(base, y, abroad=False) == pytest.approx(70, abs=0.02)
    assert free_gain(base, y, abroad=True) == pytest.approx(100, abs=0.02)


def test_no_gain_is_taxed_at_a_rate_of_0() -> None:
    base = replace(_base((-100, False)), gains_rate=0.0)
    assert free_gain(base, base.year(YEAR), abroad=False) is None


def test_the_room_until_the_surtax() -> None:
    base = _base((100_000, False))
    room = surtax_room(Income(500_000, YEAR), base.year(YEAR))
    assert room is not None
    assert (room.threshold, room.left) == (721_560, 121_560)
    assert surtax(500_000, 100_000 + room.left, YEAR) == 0
    assert surtax(500_000, 100_000 + room.left + 100, YEAR) == pytest.approx(3)
    over = surtax_room(Income(700_000, YEAR), base.year(YEAR))
    assert over is not None
    assert over.left == -78_440
    assert surtax(700_000, 100_000, YEAR) == pytest.approx(0.03 * 78_440)
    assert surtax_room(None, base.year(YEAR)) is None


VALUES = st.integers(-20_000, 20_000).map(float)
SOLD = st.lists(st.tuples(VALUES, st.booleans(), st.integers(1, 3)), max_size=8)
RULES = st.builds(
    LossRules,
    foreign_first=st.booleans(),
    funds=st.booleans(),
    dividends=st.booleans(),
    carry=st.booleans(),
)


@st.composite
def paid_out(draw: st.DrawFn) -> Dividend:
    """Withheld abroad and owed in account 3, withheld here in the others."""
    account = draw(st.integers(1, 3))
    there = draw(st.sampled_from([0.0, 0.15, 0.25]))
    issuer = draw(st.sampled_from([US, IL]))
    gross = float(draw(st.integers(1, 5_000)))
    rate, foreign = (0.25 - there, there) if issuer == US else (0.25, 0.0)
    return Dividend(
        DAY, gross, 0.0, rate, issuer, account, "S", account == 3 and issuer == US, foreign
    )


@given(SOLD, st.lists(paid_out(), max_size=4), st.integers(0, 9_000), RULES)
def test_the_parts_are_the_year(
    sold: list[tuple[float, bool, int]], dividends: list[Dividend], carried: int, rules: LossRules
) -> None:
    base = _base(*((v, a) for v, a, _ in sold), dividends=tuple(dividends), carried=carried)
    base = replace(base, rules=rules)
    y = base.year(YEAR)
    accounts, withholds = [a for _, _, a in sold], {1: True, 2: True, 3: False}
    got = split(base, accounts, withholds, y)
    assert sum(got.banks.values()) + got.own + got.between == pytest.approx(y.due, abs=1e-6)
    for a in (1, 2):  # a bank that is the only account has the whole year
        alone = only(base, accounts, YEAR, lambda b, a=a: b == a)
        assert got.banks[a] == pytest.approx(alone.year(YEAR).due)
    # One account holds everything, and nothing came into the year: nothing is between.
    one = replace(base, carried=None, dividends=[replace(d, account_id=1) for d in dividends])
    whole = split(one, [1] * len(sold), {1: True}, one.year(YEAR))
    assert whole.between == pytest.approx(0, abs=1e-6)


@given(SOLD, st.lists(paid_out(), max_size=4), st.integers(0, 9_000), RULES, st.booleans())
def test_up_to_the_free_gain_nothing_is_added_and_past_it_something_is(
    sold: list[tuple[float, bool, int]],
    dividends: list[Dividend],
    carried: int,
    rules: LossRules,
    abroad: bool,
) -> None:
    base = _base(*((v, a) for v, a, _ in sold), dividends=tuple(dividends), carried=carried)
    base = replace(base, rules=rules, incomes=[Income(700_000, YEAR)])
    y = base.year(YEAR)
    free = free_gain(base, y, abroad=abroad)
    assert free is not None
    # Found by halving until the two ends are an agora apart: a loss may be passed by less.
    assert 0 <= free <= y.carried_in - y.losses + AGORA

    def costs(gain: float) -> float:
        return base.added(YEAR, [(DAY, gain, abroad)]).tax

    taxes = [costs(free * k / 4) for k in range(5)]
    assert taxes == pytest.approx([0] * 5, abs=1e-5)
    after = [costs(free + step) for step in (0.5, 50, 5_000)]
    assert 0 < after[0] <= after[1] + 1e-6 <= after[2] + 2e-6
