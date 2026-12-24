"""RM3 (ADR 0225): the half-years and their dates, a piece by Form 1325's columns, and the
half-year's advance by hand, against a scalar model and by its invariants."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.data.calendar_events import tax_dates
from app.ledger import tax
from app.ledger.advance import (
    Half,
    Losses,
    Results,
    advances,
    form_row,
    half_of,
    reminders,
    report_year,
)
from app.ledger.book import Piece
from app.ledger.bought_back import AGORA
from app.planner.capital_gains import LAW, STRICT, LossRules

BUY, SALE = date(2025, 2, 3), date(2026, 5, 4)


# The dates


def test_the_two_half_years_and_their_reports() -> None:
    first, second = Half(2026, 1), Half(2026, 2)
    assert (first.start, first.end, first.due) == (
        date(2026, 1, 1),
        date(2026, 6, 30),
        date(2026, 7, 31),
    )
    assert (second.start, second.end, second.due) == (
        date(2026, 7, 1),
        date(2026, 12, 31),
        date(2027, 1, 31),
    )
    # 31 July 2026 is a Friday and 31 July 2027 a Saturday: the Thursday before. 31 January 2027
    # is a Sunday, a working day.
    assert first.report_by == date(2026, 7, 30)
    assert Half(2027, 1).report_by == date(2027, 7, 29)
    assert second.report_by == second.due


@given(st.dates(date(2006, 1, 1), date(2090, 1, 1)))
def test_every_day_is_in_its_half_and_the_calendar_has_its_report(day: date) -> None:
    half = half_of(day)
    assert half.start <= day <= half.end
    assert [e.day for e in tax_dates(half.end, half.end + timedelta(days=31))][-1] == half.due
    assert 0 <= (half.due - half.report_by).days <= 2
    assert half.report_by.weekday() not in {4, 5}


def test_a_report_is_reminded_of_before_its_day_and_after_it() -> None:
    second = Half(2026, 2)  # by Sunday 31 January 2027
    assert reminders(date(2026, 12, 31), 30) == []
    assert reminders(date(2027, 1, 1), 30) == [second]
    assert reminders(date(2027, 1, 31), 30) == [second]
    assert reminders(date(2027, 3, 2), 30) == [second]
    assert reminders(date(2027, 3, 3), 30) == []
    assert reminders(date(2026, 12, 2), 60) == [second]  # the half-year is not over yet
    assert reminders(date(2027, 1, 20), 0) == []


def test_the_papers_open_on_the_year_the_reminder_is_of() -> None:
    assert report_year(date(2027, 1, 31), 0) == 2026
    assert report_year(date(2027, 2, 1), 0) == 2027
    assert report_year(date(2027, 3, 2), 30) == 2026
    assert report_year(date(2027, 3, 3), 30) == 2027
    assert report_year(date(2027, 8, 10), 30) == 2027  # January to June, late
    for days in range(400):
        day = date(2026, 9, 1) + timedelta(days=days)
        assert {h.year for h in reminders(day, 30)} <= {report_year(day, 30)}


# A piece on the form


def _piece(currency: str, proceeds: float, cost: float, cost_ils: float | None) -> Piece:
    return Piece(1, "A", currency, SALE, BUY, 10.0, proceeds, cost, cost_ils)  # type: ignore[arg-type]


def _dollar(proceeds: float, bought_at: float) -> Piece:
    """$100 of cost bought at that rate."""
    return _piece("USD", proceeds, 100.0, 100.0 * bought_at)


def test_a_dollar_gain_is_after_the_dollars_rise() -> None:
    """$100 at 3.5 is 350; the dollar at 4.2 is a rise of 1.2: 420. Sold for $130: 546. A gain
    of 126."""
    got = form_row(_dollar(130, 3.5), tax.Indexes(lambda _: 4.2, None))
    assert (got.cost, got.rise, got.adjusted) == pytest.approx((350, 1.2, 420))
    assert (got.proceeds, got.gain, got.loss) == pytest.approx((546, 126, 0))
    assert not got.fell


def test_a_gain_smaller_than_the_rise_is_neither_a_gain_nor_a_loss() -> None:
    got = form_row(_dollar(90, 3.5), tax.Indexes(lambda _: 4.2, None))  # 378 of 350 and 420
    assert (got.gain, got.loss) == (0, 0)


def test_a_fall_of_the_dollar_is_taken_off_the_loss_and_marked() -> None:
    """$100 at 4 is 400, the dollar falls to 3. Sold for $80: 240. The form's A less D is 160; of
    it 100 is the dollar's fall, so the loss is 60. Sold for $140: 420, a gain of 20 whole."""
    ix = tax.Indexes(lambda _: 3.0, None)
    lost = form_row(_dollar(80, 4.0), ix)
    assert (lost.rise, lost.adjusted) == (1, 400)
    assert (lost.gain, lost.loss, lost.fell) == (0, pytest.approx(60), True)
    won = form_row(_dollar(140, 4.0), ix)
    assert (won.gain, won.loss, won.fell) == (pytest.approx(20), 0, False)


def test_a_loss_at_an_unmoved_rate_is_not_marked_as_a_fall() -> None:
    """A part of a lot sold the day it was bought: its shekel cost and its indexed one are the same
    amount, multiplied in another order."""
    for part in range(1, 50):
        cost = 1234.56 * part / 50
        piece = _piece("USD", cost / 2, cost, 1234.56 * 3.317 * (part / 50))
        assert not form_row(piece, tax.Indexes(lambda _: 3.317, None)).fell


def test_what_is_not_known_is_left_empty() -> None:
    no_rate = form_row(_dollar(130, 3.5), tax.Indexes(lambda _: None, None))
    assert (no_rate.cost, no_rate.proceeds, no_rate.gain, no_rate.loss) == (350, None, None, None)
    no_cost = form_row(_piece("USD", 130, 100, None), tax.Indexes(lambda _: 4.0, None))
    assert (no_cost.cost, no_cost.rise, no_cost.adjusted, no_cost.gain) == (None,) * 4
    assert no_cost.proceeds == 520
    free = form_row(_piece("ILS", 130, 0, 0), tax.Indexes(lambda _: None, None))
    assert (free.rise, free.gain) == (1, 130)


@given(
    proceeds=st.floats(0, 1000),
    cost=st.floats(0.01, 1000),
    bought_at=st.floats(2.5, 5),
    sold_at=st.floats(2.5, 5),
)
def test_the_forms_columns_agree_with_each_other_and_with_the_tax(
    proceeds: float, cost: float, bought_at: float, sold_at: float
) -> None:
    piece, ix = (
        _piece("USD", proceeds, cost, cost * bought_at),
        tax.Indexes(lambda _: sold_at, None),
    )
    got = form_row(piece, ix)
    assert got.gain is not None
    assert got.loss is not None
    assert got.gain - got.loss == pytest.approx(tax.taxable_ils(piece, ix), abs=1e-9)
    a, c, d = got.cost or 0.0, got.adjusted or 0.0, got.proceeds or 0.0
    assert got.gain == pytest.approx(max(d - c, 0.0), abs=1e-6)
    assert got.loss <= max(a - d, 0.0) + 1e-6
    # A fall that takes off less than an agora is not marked.
    assert got.fell or got.loss == pytest.approx(max(a - d, 0.0), abs=AGORA)


# The advance


def _nets(
    halves: list[Results], carried: float, how: Losses, rules: LossRules = LAW
) -> list[float]:
    return [a.net for a in advances(halves, carried, how, rules)]


def test_by_the_guidance_unused_losses_go_to_the_next_half_year() -> None:
    """Gains of 100 and losses of 30 with 90 carried in: nothing, and 20 left. Then gains of 80
    and losses of 10: 80 - 10 - 20 = 50."""
    halves = [Results(100, 30), Results(80, 10)]
    first, second = advances(halves, 90, "guidance", LAW)
    assert (first.used, first.net) == (100, 0)
    assert (second.used, second.net) == (30, 50)


def test_strict_takes_the_same_half_years_losses_only() -> None:
    assert _nets([Results(100, 130), Results(80, 10)], 90, "strict") == [0, 70]


def test_the_banks_unused_loss_counts_only_when_lenient_and_once() -> None:
    """The bank has 60 unused in June and still 60 in December. Lenient: the first half-year's 40
    use 40 of it, so 20 is left for the second. By the guidance both say what it would take off."""
    halves = [Results(40, 0, 60), Results(100, 0, 60)]
    assert _nets(halves, 0, "lenient") == [0, 80]
    guided = advances(halves, 0, "guidance", LAW)
    assert [(a.net, a.with_approval) for a in guided] == [(40, 40), (100, 60)]
    assert [a.with_approval for a in advances(halves, 0, "strict", LAW)] == [0, 0]


def test_the_years_own_loss_rules_come_first() -> None:
    halves = [Results(100, 30, 50)]
    assert _nets(halves, 90, "lenient", LossRules(set_off=False)) == [100]
    assert _nets(halves, 10, "guidance", STRICT) == [70]  # no loss is carried on


Amount = st.floats(0, 1e6)
Halves = st.lists(st.builds(Results, Amount, Amount, Amount), min_size=2, max_size=2)


def _golden(halves: list[Results], carried: float, how: Losses) -> list[float]:
    """The scalar model: each half-year's gain meets the losses one by one, the oldest first."""
    losses = [] if how == "strict" else [carried]
    borrowed = 0.0
    nets: list[float] = []
    for h in halves:
        if how == "strict":
            losses = []
        losses.append(h.losses)
        gain = h.gains
        for i, loss in enumerate(losses):
            take = gain if gain < loss else loss
            gain -= take
            losses[i] = loss - take
        if how == "lenient" and h.withheld_loss > borrowed:
            take = min(gain, h.withheld_loss - borrowed)
            gain -= take
            borrowed += take
        nets.append(gain)
    return nets


@given(halves=Halves, carried=Amount)
def test_the_advance_is_the_scalar_models(halves: list[Results], carried: float) -> None:
    nets: dict[Losses, list[float]] = {}
    for how in ("guidance", "lenient", "strict"):
        got = advances(halves, carried, how, LAW)
        nets[how] = [a.net for a in got]
        assert nets[how] == pytest.approx(_golden(halves, carried, how), rel=1e-9, abs=1e-6)
        assert all(
            a.used + a.net == pytest.approx(h.gains) for a, h in zip(got, halves, strict=True)
        )
        assert all(0 <= a.with_approval <= a.net for a in got)
    for lenient, guidance, strict in zip(
        nets["lenient"], nets["guidance"], nets["strict"], strict=True
    ):
        assert lenient <= guidance + 1e-6
        assert guidance <= strict + 1e-6
    # A loss of the second half-year comes too late for the first one's advance, so the two are
    # never less than the year's own result.
    whole = sum(h.gains - h.losses for h in halves) - carried
    assert sum(nets["guidance"]) >= whole - 1e-6
