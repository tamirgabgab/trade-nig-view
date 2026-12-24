"""The rules of ``app.planner.capital_gains`` on the sources' own worked examples (read
2026-12-03): Income Tax Circular 10/2025's annex (a dollar security, the shekel rate as the
index) and Circular 22/2002's layers (first in, first out, with the CPI)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.planner.capital_gains import RULES, Paid, YearResults, first_in, settle, taxable


def _piece(dollars_in: float, rate_in: float, dollars_out: float, rate_out: float) -> float:
    cost = dollars_in * rate_in
    proceeds = dollars_out * rate_out
    indexed = cost * rate_out / rate_in
    return float(taxable(np.array([proceeds]), np.array([cost]), np.array([indexed]))[0])


@pytest.mark.parametrize(
    ("dollars_in", "rate_in", "dollars_out", "rate_out", "expected"),
    [
        # Example 1: proceeds 4,440, cost 3,400, gain 1,040, inflationary 300, real 740.
        (1_000, 3.4, 1_200, 3.7, 740.0),
        # Example 2: 2,960 against 3,400: the nominal loss (440), not indexed.
        (1_000, 3.4, 800, 3.7, -440.0),
        # Example 2b: rate 5: gain 600, inflationary 1,600 capped at it: nothing taxed.
        (1_000, 3.4, 800, 5.0, 0.0),
        # Example 3: the dollar fell: gain 380, inflationary (300) counted as 0.
        (1_000, 3.7, 1_200, 3.4, 380.0),
        # Example 4: loss (640), inflationary (300) not allowed: loss (340).
        (1_000, 3.7, 900, 3.4, -340.0),
    ],
)
def test_circular_10_2025_examples(
    dollars_in: float, rate_in: float, dollars_out: float, rate_out: float, expected: float
) -> None:
    assert _piece(dollars_in, rate_in, dollars_out, rate_out) == pytest.approx(expected, abs=1e-9)


def test_the_uncovered_case_is_neither_gain_nor_loss() -> None:
    # $1,000 at 3.7 sold for $1,050 at 3.4: G = -130, I = -300; no example covers it (0 here).
    assert _piece(1_000, 3.7, 1_050, 3.4) == 0.0


def test_circular_22_2002_layers_first_in_first_out_with_the_cpi() -> None:
    # 100 shares for 500 (CPI 100), 100 more for 1,100 (CPI 110); 150 sold for 1,500 (CPI 140).
    units = np.array([[100.0, 100.0]])
    taken = first_in(units, np.array([150.0]))
    assert taken.tolist() == [[100.0, 50.0]]
    share = taken[0] / units[0]
    cost = share * np.array([500.0, 1_100.0])
    proceeds = taken[0] * 10.0
    indexed = cost * 140.0 / np.array([100.0, 110.0])
    pieces = taxable(proceeds, cost, indexed)
    # Layer 1: proceeds 1,000, cost 500, inflationary 200, real 300. Layer 2: the nominal (50).
    assert pieces.tolist() == pytest.approx([300.0, -50.0])
    year = YearResults()
    for piece in pieces.tolist():
        year.add(piece, abroad=False)
    assert settle(year, 0.0, [], 0.25).taxable == pytest.approx(250.0)


def test_circular_22_2002_first_in_first_out_without_inflation() -> None:
    # 100 at 100, 100 at 110, 100 at 108; 80 sold at 105: the first lot's, a gain of 400.
    units = np.array([[100.0, 100.0, 100.0]])
    taken = first_in(units, np.array([80.0]))[0]
    cost = float((taken * np.array([100.0, 110.0, 108.0])).sum())
    assert taken.tolist() == [80.0, 0.0, 0.0]
    assert 80 * 105.0 - cost == 400.0


def test_a_year_sets_off_carries_and_returns_dividend_tax() -> None:
    # A gain uses the carried loss first.
    gain = YearResults(gains=1_000.0)
    year = settle(gain, 300.0, [], 0.25)
    assert replace(year, spared=(0.0,), returned=(0.0,)) == settle(
        gain, 300.0, [Paid(50.0, 0.25)], 0.25
    )
    assert (year.taxable, year.carried, year.used) == (700.0, 0.0, 300.0)
    # A loss returns the year's dividend tax, the most taxed first, and carries the rest.
    loss = YearResults(losses=-1_000.0)
    year = settle(loss, 200.0, [Paid(300.0, 0.10), Paid(500.0, 0.25)], 0.25)
    assert (year.taxable, year.against_dividends) == (0.0, 800.0)
    assert year.refund == pytest.approx(500 * 0.25 + 300 * 0.10)
    assert year.carried == pytest.approx(400.0)
    assert year.spared == (300.0, 500.0)  # of each dividend, in the order given
    # Above 25 % on dividends (a substantial shareholder) the loss is only carried.
    year = settle(loss, 0.0, [Paid(500.0, 0.30)], 0.30)
    assert (year.refund, year.carried) == (0.0, 1_000.0)
    # An Israeli dividend Israel did not tax is exempt, or was not recorded: no loss is spent on it.
    assert settle(YearResults(losses=-100.0), 0.0, [Paid(500.0, 0.0)], 0.25).carried == 100.0


def test_every_rule_names_its_source_and_date() -> None:
    official = ("https://www.gov.il/", "https://www.btl.gov.il/")
    assert all(r.source and r.read for r in RULES)
    # Read at an official source, or marked: the half-year advance's losses are known only as a
    # tax firm quotes the guidance (RM3, ADR 0225), and circular 26/2002 as one keeps it (ADR 0250).
    assert all(r.verified == r.url.startswith(official) for r in RULES)
    assert [r.id for r in RULES if not r.verified] == ["advance_losses", "foreign_credit_whole"]


finite = st.floats(min_value=0.0, max_value=1e7, allow_nan=False)


@given(finite, st.floats(min_value=1.0, max_value=1e7), st.floats(min_value=0.2, max_value=5.0))
def test_a_piece_is_never_more_than_its_gain_nor_less_than_its_loss(
    proceeds: float, cost: float, index: float
) -> None:
    piece = float(taxable(np.array([proceeds]), np.array([cost]), np.array([cost * index]))[0])
    gain = proceeds - cost
    assert min(gain, 0.0) <= piece <= max(gain, 0.0)


@given(st.lists(finite, min_size=1, max_size=6), st.floats(min_value=0.0, max_value=1.0))
def test_first_in_takes_exactly_what_is_sold_oldest_first(lots: list[float], share: float) -> None:
    units = np.array([lots])
    sold = share * units.sum()
    taken = first_in(units, np.array([sold]))[0]
    assert taken.sum() == pytest.approx(sold, rel=1e-12, abs=1e-6)
    assert np.all(taken <= units[0])
    assert np.all(taken >= 0)
    # A lot gives anything only once every older one is gone.
    partial = np.flatnonzero((taken > 0) & (taken < units[0]))
    assert len(partial) <= 1
