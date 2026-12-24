"""RM0 (ADR 0216): a tax year's losses by where they came from, and what is credited of the tax
withheld abroad (ADR 0250). ``settle`` against a brute force that tries every legal split of small
whole amounts, its invariants, the circulars' cases by hand, and the lenient rules against the
engine as it was before."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from itertools import product

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from app.planner.capital_gains import (
    LAW,
    LENIENT,
    STRICT,
    LossRules,
    Paid,
    YearResults,
    settle,
)

RATE = 0.25


def _dividend_tax(left: float, paid: Sequence[Paid]) -> float:
    """Israel's tax on ``left`` of the dividends ``paid`` abroad, by the law's own words: its rate
    on them, less all the tax withheld there, not below 0 (sections 200 and 204(b))."""
    return max(RATE * left - sum(d.foreign * d.amount for d in paid), 0.0)


def _best(year: YearResults, dividends: Sequence[Paid], whole: bool) -> tuple[float, float]:
    """The least tax the law allows (25% of the gains left, less the dividends' tax that comes
    back) and the loss that is then carried, by trying every split in whole shekels, where the
    best one is (``dividends``). ``whole``: the tax withheld abroad is credited whole; else each
    dividend's tax comes back by its part.

    A split gives each loss (Israeli, abroad) to each pocket (the gains and the dividends, Israeli
    or abroad). It is legal when (3.8) a loss from abroad reaches an Israeli pocket only with every
    pocket abroad used up, and (4.2) a loss is left only with every pocket used up."""
    losses = [int(-year.losses), int(-year.losses_abroad)]
    pockets = [(int(year.gains), RATE, False), (int(year.gains_abroad), RATE, True)]
    basket = [d for d in dividends if whole and d.foreign > 0]
    pockets += [
        (int(d.amount), d.rate, d.abroad) for d in dividends if not d.fund and d not in basket
    ]
    # An Israeli dividend with no tax recorded is exempt (6.2): no pocket.
    pockets = [p for p in pockets if p[0] > 0 and (p[1] > 0 or p[2])]
    received = int(sum(d.amount for d in basket))
    if received > 0:
        pockets.append((received, 0.0, True))
    full = RATE * (year.gains + year.gains_abroad)
    best: tuple[float, float] | None = None
    ranges = [range(min(size, losses[0]) + 1) for size, _, _ in pockets]
    for home in product(*ranges):
        if sum(home) > losses[0]:
            continue
        rooms = [
            range(min(size - h, losses[1]) + 1)
            for (size, _, _), h in zip(pockets, home, strict=True)
        ]
        for away in product(*rooms):
            if sum(away) > losses[1]:
                continue
            used = [h + a for h, a in zip(home, away, strict=True)]
            left = [size - u for (size, _, _), u in zip(pockets, used, strict=True)]
            crossed = any(a > 0 and not p[2] for a, p in zip(away, pockets, strict=True))
            if crossed and any(x > 0 and p[2] for x, p in zip(left, pockets, strict=True)):
                continue
            rest = sum(losses) - sum(used)
            if rest > 0 and any(x > 0 for x in left):
                continue
            tax = full - sum(u * p[1] for u, p in zip(used, pockets, strict=True))
            if received > 0:
                tax -= _dividend_tax(received, basket) - _dividend_tax(received - used[-1], basket)
            if best is None or (tax, -rest) < (best[0] - 1e-12, -best[1]):
                best = (tax, rest)
    assert best is not None
    return best


flag = st.booleans()
small = st.integers(0, 4)


def _taxed_abroad(amount: float, there: float) -> Paid:
    return Paid(amount, RATE - there, abroad=True, foreign=there)


def _dividends(
    amounts: st.SearchStrategy[float],
    rates: st.SearchStrategy[float],
    taxed: st.SearchStrategy[float],
) -> st.SearchStrategy[Paid]:
    """A dividend of Israel or of a fund there, or one from abroad: taxed in Israel alone, or
    (``taxed`` its amounts) with a tax withheld there and Israel's part up to its rate."""
    never = st.just(0.0)
    return st.one_of(
        st.builds(Paid, amounts, rates, st.just(False), flag, never),
        st.builds(Paid, amounts, rates, st.just(True), st.just(False), never),
        st.builds(_taxed_abroad, taxed, rates),
    )


#: A dividend taxed abroad is of 5: a loss returns Israel's tax on it up to 2 or 3 of them (10% or
#: 15% withheld), whole shekels that the brute force tries.
dividends = st.lists(
    _dividends(
        small.map(float), st.sampled_from([0.0, 0.1, 0.15, 0.25]), st.sampled_from([0.0, 5.0])
    ),
    max_size=3,
)


@given(small, small, small, small, dividends, flag)
@example(4, 0, 0, 4, [Paid(2, 0.0, abroad=True)], False)
@example(0, 0, 0, 4, [Paid(4, 0.10, abroad=True, foreign=0.15), Paid(4, 0.25)], False)
def test_the_law_is_the_least_tax_of_every_legal_split(
    gains: int,
    losses: int,
    gains_abroad: int,
    losses_abroad: int,
    paid: list[Paid],
    pro_rata: bool,
) -> None:
    year = YearResults(gains, -losses, gains_abroad, -losses_abroad)
    got = settle(year, 0.0, paid, RATE, LossRules(pro_rata_credit=pro_rata))
    tax, carried = _best(year, paid, not pro_rata)
    assert RATE * got.taxable - got.refund == pytest.approx(tax, abs=1e-9)
    assert got.carried == pytest.approx(carried, abs=1e-9)


amount = st.floats(0, 1e6)
years = st.builds(YearResults, amount, amount.map(lambda x: -x), amount, amount.map(lambda x: -x))
paids = st.lists(_dividends(amount, st.floats(0, 0.25), amount), max_size=4)
israeli = st.lists(
    st.builds(Paid, amount, st.floats(0.01, 0.25), *[st.just(False)] * 2, st.just(0.0)),
    max_size=3,
)
all_rules = st.builds(LossRules, *[flag] * 6)


@given(years, amount, paids, all_rules)
def test_no_shekel_of_a_loss_is_lost_or_counted_twice(
    year: YearResults, carried: float, paid: list[Paid], rules: LossRules
) -> None:
    got = settle(year, carried, paid, RATE, rules)
    assert min(got.taxable, got.against_dividends, got.refund, got.carried, got.used) >= 0
    gains = year.gains + year.gains_abroad
    if not rules.set_off:
        assert got == settle(YearResults(gains), 0.0, [], RATE, rules)
        return
    before = carried if rules.carry else 0.0
    losses = -(year.losses + year.losses_abroad) + before
    placed = (gains - got.taxable) + got.against_dividends
    if rules.carry:
        assert placed + got.carried == pytest.approx(losses, rel=1e-9, abs=1e-6)
    else:
        assert got.carried == 0
        assert placed <= losses + 1e-6
    assert len(got.spared) == len(got.returned) == len(paid)
    for d, spared, returned in zip(paid, got.spared, got.returned, strict=True):
        assert -1e-6 <= spared <= d.amount + 1e-6
        assert -1e-6 <= returned <= d.amount * d.rate + 1e-6


@given(years, amount, paids, all_rules)
def test_every_shekel_withheld_abroad_is_credited_or_left(
    year: YearResults, carried: float, paid: list[Paid], rules: LossRules
) -> None:
    """The foreign tax is credited against Israel's tax on what the losses left of the dividends
    from abroad, all of them together, and what is above it is left (section 205A). By the
    stricter choice, or when a loss returns no dividend tax, nothing is."""
    got = settle(year, carried, paid, RATE, rules)
    if not rules.set_off or not rules.dividends or rules.pro_rata_credit:
        assert got.foreign_left == 0
        return
    pairs = zip(paid, got.spared, got.returned, strict=True)
    basket = [x for x in pairs if x[0].foreign > 0]
    left = sum(d.amount - spared for d, spared, _ in basket)
    withheld = sum(d.amount * d.foreign for d, _, _ in basket)
    assert got.foreign_left == pytest.approx(max(withheld - RATE * left, 0.0), rel=1e-9, abs=1e-6)
    stays = sum(d.amount * d.rate - returned for d, _, returned in basket)
    assert stays == pytest.approx(_dividend_tax(left, [d for d, _, _ in basket]), abs=1e-6)


@given(years, amount, paids, all_rules)
def test_a_part_of_the_credit_never_taxes_less_than_all_of_it(
    year: YearResults, carried: float, paid: list[Paid], rules: LossRules
) -> None:
    whole, part = (
        settle(year, carried, paid, RATE, replace(rules, pro_rata_credit=x)) for x in (False, True)
    )
    assert whole.taxable == pytest.approx(part.taxable, rel=1e-9, abs=1e-6)
    assert whole.refund >= part.refund - 1e-6
    assert whole.carried >= part.carried - 1e-6


@given(years, amount, paids)
def test_stricter_rules_never_tax_less(year: YearResults, carried: float, paid: list[Paid]) -> None:
    """The year's own tax. With a loss from earlier years the lenient rules and the law may spend it
    in different years, so those two are compared without one."""

    def owed(rules: LossRules, earlier: float) -> float:
        got = settle(year, earlier, paid, RATE, rules)
        return RATE * got.taxable - got.refund

    assert owed(LENIENT, 0.0) <= owed(LAW, 0.0) + 1e-6
    assert owed(LAW, carried) <= owed(STRICT, carried) + 1e-6
    assert owed(STRICT, carried) <= owed(LossRules(set_off=False), carried) + 1e-6


def _before(
    net: float, carried: float, paid: Sequence[tuple[float, float]], rate: float
) -> tuple[float, float, float, float]:
    """``settle`` as it was until RM0, word for word: (taxable, against dividends, refund, on)."""
    if net >= 0.0:
        used = min(carried, net)
        return net - used, 0.0, 0.0, carried - used
    loss = -net
    offset = refund = 0.0
    if rate <= 0.25:
        for amount_, kept in sorted(paid, key=lambda d: -d[1]):
            if kept <= 0.0 or offset >= loss:
                continue
            take = min(amount_, loss - offset)
            offset += take
            refund += take * kept
    return 0.0, offset, refund, carried + loss - offset


@given(years, amount, paids, st.sampled_from([0.25, 0.3]))
def test_the_lenient_rules_are_the_estimate_before(
    year: YearResults, carried: float, paid: list[Paid], rate: float
) -> None:
    """With the credit by its part too: until ADR 0250 no rule credited all of it."""
    got = settle(year, carried, paid, rate, replace(LENIENT, pro_rata_credit=True))
    net = year.gains + year.losses + year.gains_abroad + year.losses_abroad
    want = _before(net, carried, [(d.amount, d.rate) for d in paid], rate)
    assert (got.taxable, got.against_dividends, got.refund, got.carried) == pytest.approx(
        want, rel=1e-9, abs=1e-6
    )


@given(amount, amount, amount, israeli)
def test_an_all_israeli_year_is_as_before(
    gains: float, losses: float, carried: float, paid: list[Paid]
) -> None:
    year = YearResults(gains, -losses)
    assert settle(year, carried, paid, RATE) == settle(year, carried, paid, RATE, LENIENT)


#: An American dividend of 4,000 with 25% withheld there: Israel's part is 0.
US = Paid(4_000.0, 0.0, abroad=True, foreign=0.25)


def test_a_loss_from_abroad_goes_first_against_the_dividends_from_abroad() -> None:
    """Circular 10/2025, 3.8 and 6.3: 4,000 of the 10,000 lost on an American share go against the
    American dividend, though its tax was all paid there; 6,000 reach the Israeli gain."""
    got = settle(YearResults(gains=10_000, losses_abroad=-10_000), 0.0, [US], RATE)
    assert (got.taxable, got.against_dividends, got.refund) == (4_000, 4_000, 0)
    assert got.carried == 0


def test_a_loss_is_carried_only_after_the_years_own_set_offs() -> None:
    """4.2: with no gain the American dividend uses 4,000, and 6,000 go on; an Israeli loss too."""
    for year in (YearResults(losses_abroad=-10_000), YearResults(losses=-10_000)):
        assert settle(year, 0.0, [US], RATE).carried == 6_000


def test_what_an_israeli_fund_paid_out_takes_no_loss() -> None:
    """3.7: the tax withheld on it does not come back, and the loss goes on whole."""
    fund = Paid(5_000.0, 0.25, fund=True)
    got = settle(YearResults(losses=-5_000), 0.0, [fund], RATE)
    assert (got.refund, got.carried) == (0, 5_000)
    share = settle(YearResults(losses=-5_000), 0.0, [fund._replace(fund=False)], RATE)
    assert (share.refund, share.carried) == (1_250, 0)


def test_the_strict_rules_count_the_years_own_gains_only() -> None:
    """No dividend tax back and nothing carried, in or on; the loss from abroad is still spent on
    the dividend from there first, or the strict estimate would be below the law's."""
    year = YearResults(gains=10_000, losses_abroad=-12_000)
    paid = [Paid(5_000.0, 0.25), US]
    strict = settle(year, 700.0, paid, RATE, STRICT)
    assert (strict.taxable, strict.refund, strict.carried, strict.used) == (2_000, 0, 0, 0)
    none = settle(year, 700.0, paid, RATE, LossRules(set_off=False))
    assert (none.taxable, none.refund, none.carried) == (10_000, 0, 0)


#: 10,000 from abroad with 15% withheld there: 1,000 more to Israel while no loss is set against it.
ABROAD = Paid(10_000.0, 0.10, abroad=True, foreign=0.15)


@pytest.mark.parametrize(
    ("loss", "whole", "left", "part"),
    [
        (0, 1_000, 0, 1_000),
        (2_000, 500, 0, 800),
        (4_000, 0, 0, 600),
        (7_000, 0, 750, 300),
        (10_000, 0, 1_500, 0),
    ],
)
def test_the_tax_withheld_abroad_is_credited_whole_against_what_the_loss_left(
    loss: float, whole: float, left: float, part: float
) -> None:
    """The 1,500 withheld abroad stand against 25% of what the loss left: of 8,000, 2,000 less
    1,500; of 3,000, 750, and 750 more are for later years. By its part, 10% of what is left."""
    year = YearResults(losses_abroad=-loss)
    got = settle(year, 0.0, [ABROAD], RATE)
    assert 1_000 - got.refund == pytest.approx(whole)
    assert got.foreign_left == pytest.approx(left)
    got = settle(year, 0.0, [ABROAD], RATE, LossRules(pro_rata_credit=True))
    assert (1_000 - got.refund, got.foreign_left) == (pytest.approx(part), 0)


def test_the_circulars_example_of_a_loss_and_a_foreign_tax() -> None:
    """Circular 26/2002, 5.2: 100,000 from abroad taxed 40% there, 60,000 lost, Israel's rate 36%.
    All 40,000 stand against 14,400 and 25,600 are left. At 25%, the rate a securities' loss is
    set against, 10,000 of the 25,000 that 25% there is are credited and 15,000 are left."""
    credited = 0.36 * 40_000
    assert (credited, 40_000 - credited) == (14_400, 25_600)
    paid = Paid(100_000.0, 0.0, abroad=True, foreign=0.25)
    got = settle(YearResults(losses_abroad=-60_000), 0.0, [paid], RATE)
    assert (got.refund, got.foreign_left) == (0, 15_000)


def test_a_lenient_pool_spends_no_loss_where_no_tax_returns() -> None:
    """6,000 of the 10,000 are covered by the tax withheld abroad: a loss of 7,000 takes the 4,000
    that are not, and 3,000 go on."""
    got = settle(YearResults(losses=-7_000), 0.0, [ABROAD], RATE, LENIENT)
    assert got.spared == (pytest.approx(4_000),)
    assert (got.refund, got.carried) == (pytest.approx(1_000), pytest.approx(3_000))
    assert got.foreign_left == 0
