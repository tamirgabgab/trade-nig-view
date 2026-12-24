"""RM8 (ADR 0238): a year's costs by hand, and against what RM7's contributions take off a profit;
the list of the funds' fees."""

from __future__ import annotations

import itertools
import re
from datetime import date, timedelta

import numpy as np
import pytest

from app.config import REPO_ROOT
from app.data import fund_fees
from app.data.universe import Universe
from app.ledger import costs
from app.ledger import decisions as dec
from app.ledger import performance as perf
from app.ledger.book import Currency, Kind, Txn, normalize

D0 = date(2024, 7, 1)
N = 500  # to 12 November 2025
DAYS = [D0 + timedelta(days=k) for k in range(N)]
BROKER = perf.Account(1, "brokerage", "USD")
FUND = perf.Account(
    2, "study_fund", "ILS", perf.Basket((("Q", 1.0),), fee_balance=0.01, fee_deposit=0.02)
)
_ids = itertools.count(1)


def _t(day: int, kind: Kind, currency: Currency = "USD", account: int = 1, **kw: object) -> Txn:
    return normalize(Txn(next(_ids), account, D0 + timedelta(days=day), kind, currency, **kw))  # type: ignore[arg-type]


def _flat(price: float, currency: Currency = "USD") -> perf.Prices:
    days = np.array([d.toordinal() for d in DAYS])
    return perf.Prices(days, np.full(N, price), np.full(N, price), currency)


PRICES = {"F": _flat(100.0), "S": _flat(50.0), "Q": _flat(10.0, "ILS")}


def _years(
    txns: list[Txn], accounts: list[perf.Account], funds: dict[str, float], x: float = 4.0
) -> tuple[list[costs.Year], dict[int, perf.Values]]:
    rate = np.full(N, x)
    parts = {a.id: perf.values(a, txns, DAYS, PRICES.get, rate) for a in accounts}
    return costs.by_year(DAYS, rate, accounts, parts, txns, funds), parts


def test_the_management_fee_of_a_fund_is_what_left_its_value() -> None:
    """The review of RM11: 900,000 of 1,000,000 out of a flat fund, the fee on what stayed."""
    out = 900_000.0
    txns = [
        _t(0, "balance", "ILS", account=2, amount=1_000_000.0),
        _t(5, "withdrawal", "ILS", account=2, amount=out),
    ]
    years, parts = _years(txns, [FUND], {})
    left = float(parts[2].ils[-1])
    # The first day has the balance typed: its fee is in it, and only counted.
    first = 1_000_000 * (0.99 ** (-1 / 365.25) - 1)
    assert sum(y.management for y in years) == pytest.approx(1_000_000 - out - left + first)


def test_a_years_costs_by_hand() -> None:
    txns = [
        _t(0, "deposit", amount=20_000.0),
        _t(0, "buy", symbol="F", units=100, amount=10_000.0, fee=5.0),
        _t(0, "buy", symbol="S", units=100, amount=5_000.0, fee=5.0),
        _t(10, "fee", amount=3.0),
        # 1,000 dollars are 4,000 shekels at the official rate: 40 less, and a commission of 8.
        _t(20, "fx", amount=1_000.0, fee=2.0, to_currency="ILS", to_amount=3_960.0),
        # And back at a better rate than the official one.
        _t(200, "fx", "ILS", amount=3_960.0, to_currency="USD", to_amount=1_000.0),
        _t(300, "sell", symbol="S", units=100, amount=5_000.0, fee=6.0),
    ]
    [first, second], _ = _years(txns, [BROKER], {"F": 0.01})
    assert (first.start, first.end) == (D0, date(2024, 12, 31))
    assert (second.start, second.end) == (date(2025, 1, 1), DAYS[-1])
    assert first.commissions == pytest.approx(40.0)
    assert first.account_fees == pytest.approx(12.0)
    assert first.conversions == pytest.approx(48.0)
    assert second.conversions == pytest.approx(-40.0)
    assert second.commissions == pytest.approx(24.0)
    # A flat fund worth 40,000 shekels after a fee of 1% a year.
    before = 40_000 / 0.99 ** (1 / 365.25)
    assert first.fund_fees == pytest.approx(184 * (before - 40_000))
    assert second.fund_fees == pytest.approx(316 * (before - 40_000))
    assert first.management == 0.0
    assert first.total == pytest.approx(40 + 12 + 48 + first.fund_fees)
    assert first.share == pytest.approx(first.total / first.value)
    assert 79_800 < first.value < 80_000


def test_a_whole_year_of_a_fund_takes_its_fee() -> None:
    """The day's share compounds to the year's: 1% of what there was before it."""
    before = 1.0
    taken = 0.0
    for _ in range(1461):  # four years
        after = before / (1 + costs.daily(0.01))
        taken += after * costs.daily(0.01)
        before = after
    assert before == pytest.approx(0.99**4)
    assert taken == pytest.approx(1 - 0.99**4)


def test_a_fund_of_balances_pays_by_its_basket() -> None:
    txns = [
        _t(0, "balance", "ILS", 2, amount=100_000.0),
        _t(100, "deposit", "ILS", 2, amount=10_000.0),
    ]
    [first, _], parts = _years(txns, [FUND], {"Q": 0.5})  # its members' own fees are not counted
    kept = parts[2].ils
    # What each day's fee took: the value before it less the value after it.
    want = sum(kept[i] / 0.99 ** (1 / 365.25) - kept[i] for i in range(184))
    assert first.management == pytest.approx(want + 200.0)
    assert kept[99] == pytest.approx(100_000 * 0.99 ** (99 / 365.25))
    assert first.fund_fees == first.commissions == 0.0


def test_the_commissions_and_fees_are_the_ones_taken_off_the_profit() -> None:
    """The same shekels as the lines of Decisions (RM7), an opening lot's commission in them."""
    txns = [
        _t(0, "opening_lot", symbol="F", units=3, amount=300.0, fee=1.5),
        _t(3, "deposit", amount=5_000.0),
        _t(4, "buy", symbol="S", units=10, amount=500.0, fee=2.5),
        _t(9, "fee", amount=7.0),
        _t(260, "sell", symbol="S", units=4, amount=200.0, fee=3.5),
        _t(270, "fee", "ILS", amount=11.0),
    ]
    years, parts = _years(txns, [BROKER], {})
    x = np.full(N, 4.0)
    lines = dec.contributions(parts, frozenset(), txns, DAYS, x, "ILS", 0)
    assert sum(y.commissions for y in years) == pytest.approx(
        -sum(c.fees for c in lines if c.kind == "holding")
    )
    assert sum(y.account_fees for y in years) == pytest.approx(
        -sum(c.total for c in lines if c.kind == "costs")
    )


def test_the_days_after_everything_was_taken_out_do_not_dilute_the_value() -> None:
    txns = [
        _t(0, "deposit", amount=1_000.0),
        _t(188, "fee", amount=10.0),  # 5 January 2025
        _t(188, "withdrawal", amount=990.0),
    ]
    [_, second], _ = _years(txns, [BROKER], {})
    assert (second.start, second.end) == (date(2025, 1, 1), DAYS[-1])
    assert second.value == pytest.approx(4_000.0)
    assert second.share == pytest.approx(0.01)
    [_, after], _ = _years([*txns[:1], _t(100, "withdrawal", amount=1_000.0)], [BROKER], {})
    assert (after.value, after.total, after.share) == (0.0, 0.0, None)


def test_nothing_held_costs_nothing() -> None:
    assert _years([], [], {})[0] == []
    empty = costs.Year(D0, D0, 0.0, commissions=3.0)
    assert empty.share is None


def test_the_list_of_fees_names_its_sources() -> None:
    listed = fund_fees.suggested()
    for symbol, fee in listed.items():
        assert re.fullmatch(r"[A-Z0-9.-]+", symbol)
        assert 0 < fee.pct < 1
        assert fee.source.startswith("https://")
    # Every fund of the trading universe, but the ones whose sources disagree.
    universe = Universe.load(REPO_ROOT / "backend" / "config" / "universe.toml")
    funds = {s.symbol for s in universe.symbols if s.type == "etf"}
    assert funds - listed.keys() == {"DBC", "EFA", "UUP", "HRL-F4.TA", "MTF-F115.TA"}
