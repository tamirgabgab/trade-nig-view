"""RM11 (ADR 0247): the year's income from abroad by Form 1324's lines, by hand and against a
scalar model."""

from __future__ import annotations

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.data.issuers import Country, Issuer
from app.ledger import form1324 as form
from app.ledger.tax import Dividend, Interest

DAY = date(2025, 5, 1)
RATES = {"USD": 25.0, "ILS": 15.0}


def dividend(symbol: str, country: Country, gross: float, withheld: float = 0.0) -> Dividend:
    return Dividend(DAY, gross, withheld, 0.1, Issuer("share", country), 1, symbol, owed=True)


def test_the_lines_by_hand() -> None:
    """Two American dividends of 400 and 600 with 150 withheld and a loss of 500 set against the
    second, a German one, interest in dollars and shekels, and two sales."""
    got = form.lines(
        [
            (dividend("A", "US", 400, 60), 0),
            (dividend("B", "US", 600, 90), 500),
            (dividend("SAP", "other", 100, 26), 0),
        ],
        [Interest(DAY, 80, 8, 0.15), Interest(DAY, 40, 0, 0.25, currency="USD")],
        [("A", "US", 3000), ("B", "US", 2000)],
        RATES,
    )
    assert [(x.fields, x.country, x.gross, x.set_off, x.income, x.withheld) for x in got] == [
        ((462, 431), "US", 1000, 500, 500, 150),
        ((462, 431), "other", 100, 0, 100, 26),
        ((460, 412), None, 80, 0, 80, 8),
        ((457, 417), None, 40, 0, 40, 0),
        ((439, 422), "US", 5000, 0, 5000, None),
    ]
    assert [sorted(x.symbols) for x in got] == [["A", "B"], ["SAP"], [], [], ["A", "B"]]


@pytest.mark.parametrize(
    ("rate", "fields"),
    [(15, (460, 412)), (20, (451, 428)), (25, (457, 417)), (35, (453, 415)), (47, (467, 406))],
)
def test_interest_is_on_the_line_of_its_rate(rate: float, fields: form.Fields) -> None:
    [got] = form.lines([], [Interest(DAY, 1, 0, 0)], [], {"ILS": rate})
    assert got.fields == fields


_amount = st.floats(0, 1e6)
_country = st.sampled_from(["US", "other"])


@given(
    st.lists(st.tuples(st.sampled_from("ABC"), _country, _amount, _amount, st.floats(0, 1))),
    st.lists(st.tuples(st.sampled_from(["USD", "ILS"]), _amount, _amount)),
    st.lists(st.tuples(st.sampled_from("ABC"), _country, _amount)),
    st.sampled_from([15.0, 25.0, 40.0]),
)
def test_the_lines_are_the_scalar_models(
    dividends: list[tuple[str, Country, float, float, float]],
    interest: list[tuple[str, float, float]],
    sales: list[tuple[str, Country, float]],
    dollars: float,
) -> None:
    rates = {"USD": dollars, "ILS": 15.0}
    got = form.lines(
        [(dividend(s, c, g, w), g * part) for s, c, g, w, part in dividends],
        [Interest(DAY, g, w, 0, currency=cur) for cur, g, w in interest],
        sales,
        rates,
    )
    assert len({(x.fields, x.country) for x in got}) == len(got)
    for x in got:
        gross = set_off = withheld = 0.0
        if x.fields == (462, 431):
            for _, c, g, w, part in dividends:
                if c == x.country:
                    gross, set_off, withheld = gross + g, set_off + g * part, withheld + w
        elif x.fields == (439, 422):
            gross = sum(p for _, c, p in sales if c == x.country)
        else:
            field = {15.0: (460, 412), 25.0: (457, 417)}.get
            for cur, g, w in interest:
                if field(rates[cur], (467, 406)) == x.fields:
                    gross, withheld = gross + g, withheld + w
        assert (x.gross, x.set_off) == (pytest.approx(gross), pytest.approx(set_off))
        assert x.withheld is None or x.withheld == pytest.approx(withheld)
    whole = sum(d[2] for d in dividends) + sum(i[1] for i in interest) + sum(s[2] for s in sales)
    assert sum(x.gross for x in got) == pytest.approx(whole)
