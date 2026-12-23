"""RM0 (ADR 0216): what a security is to the tax, as the app suggests it and as the user sets it."""

from __future__ import annotations

from datetime import date

import pytest

from app.config import REPO_ROOT
from app.data import fund_fees
from app.data.issuers import Country, Issuer, issuer_of
from app.data.universe import Universe
from app.ledger import securities as secs
from app.ledger.book import Currency, Kind, Txn


@pytest.fixture(scope="module")
def universe() -> Universe:
    return Universe.load(REPO_ROOT / "backend" / "config" / "universe.toml")


def _t(symbol: str | None, currency: Currency, kind: Kind = "buy") -> Txn:
    return Txn(1, 1, date(2026, 1, 5), kind, currency, symbol)


@pytest.mark.parametrize(
    ("symbol", "issuer"),
    [
        ("AAPL", Issuer("share", "US")),
        ("SPY", Issuer("fund", "US")),
        ("TEVA.TA", Issuer("share", "IL")),
        ("KSM-F74.TA", Issuer("fund", "IL")),
        ("BTC-USD", Issuer("share", "other")),
    ],
)
def test_the_universe_suggests_the_issuer(universe: Universe, symbol: str, issuer: Issuer) -> None:
    info = universe.resolve(symbol)
    assert info is not None
    assert issuer_of(info, universe.resolve) == issuer


def test_an_israeli_company_in_new_york_is_israeli_by_its_tel_aviv_ticker(
    universe: Universe,
) -> None:
    """TEVA in dollars is TEVA.TA's company. CHKP trades only in New York: a guess the user sets."""
    txns = [_t("TEVA", "USD"), _t("CHKP", "USD"), _t("XYZ.TA", "ILS")]
    got = secs.securities(txns, {}, universe.resolve)
    assert got["TEVA"].issuer == Issuer("share", "IL")
    assert got["CHKP"].issuer == Issuer("share", "US")
    assert got["XYZ.TA"].issuer == Issuer("share", "IL")
    assert not any(s.checked for s in got.values())


@pytest.mark.parametrize("currency", ["ILS", "USD"])
def test_every_fund_with_a_listed_fee_is_a_fund_of_its_country(
    universe: Universe, currency: Currency
) -> None:
    """VOO bought in shekels is American, CSPX.L in dollars Irish: neither is in the universe."""
    listed = fund_fees.suggested()
    assert sum(universe.resolve(s) is None for s in listed) == 30
    of: dict[str, Country] = {"TA": "IL", "L": "other", "": "US"}
    got = secs.securities([_t(s, currency) for s in listed], {}, universe.resolve)
    assert {s: x.issuer for s, x in got.items()} == {
        s: Issuer("fund", of[s.partition(".")[2]]) for s in listed
    }


def test_the_same_ticker_of_another_company_in_tel_aviv_is_no_twin(universe: Universe) -> None:
    teva = universe.resolve("TEVA.TA")
    assert teva is not None
    names = {"TEVA": "TEVA PHARMACEUTICAL (ADR)", "MTRX": "Matrix Service"}
    known = {s: teva.model_copy(update={"symbol": s, "name": n, "currency": "USD"})
             for s, n in names.items()}  # fmt: skip
    known |= {"TEVA.TA": teva, "MTRX.TA": teva.model_copy(update={"symbol": "MTRX.TA"})}
    assert not issuer_of(known["TEVA"], known.get).abroad
    assert issuer_of(known["MTRX"], known.get) == Issuer("share", "US")


def test_the_users_word_wins_and_is_checked(universe: Universe) -> None:
    saved = {"CHKP": Issuer("share", "IL"), "GONE": Issuer("fund", "US")}
    got = secs.securities([_t("CHKP", "USD")], saved, universe.resolve)
    assert list(got) == ["CHKP"]
    assert got["CHKP"].checked
    assert not got["CHKP"].issuer.abroad


def test_every_symbol_ever_traded_is_listed_and_cash_is_not(universe: Universe) -> None:
    """A symbol sold whole still stands behind an earlier year's tax."""
    txns = [
        _t("AAPL", "USD"),
        _t("AAPL", "USD", "sell"),
        _t("SPY", "USD", "dividend"),
        _t(None, "ILS", "deposit"),
    ]
    assert list(secs.securities(txns, {}, universe.resolve)) == ["AAPL", "SPY"]


def test_only_an_israeli_fund_is_an_israeli_fund() -> None:
    assert Issuer("fund", "IL").israeli_fund
    assert not Issuer("fund", "US").israeli_fund
    assert not Issuer("share", "IL").israeli_fund
