"""RM4 (ADR 0228): the portfolio's guard. ``step`` against a scalar golden model of "speak once,
re-arm inside a band", the US assets, the ledger's health, the words, and the daily service."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.data.issuers import Issuer
from app.ledger import allocation as alloc
from app.ledger import book, guard
from app.ledger import performance as perf
from app.ledger.book import Txn
from app.ledger.securities import Security
from app.models.settings import GuardRule

D = date(2026, 12, 21)  # a Monday
CLOSE = datetime(2026, 12, 21, 21, 0, tzinfo=UTC).timestamp()

# Speaks once


def golden(
    days: Sequence[Mapping[str, float] | None], limit: float, band: float
) -> list[list[str]]:
    """One item, one day at a time: armed, it speaks above the limit; spoken, it is armed again
    below the limit less the band, or when it is gone. A day with no numbers changes nothing."""
    out: list[list[str]] = [[] for _ in days]
    for item in sorted({i for d in days if d is not None for i in d}):
        armed = True
        for k, d in enumerate(days):
            if d is None:
                continue
            x = d.get(item)
            if x is None or x < limit - band:
                armed = True
            if armed and x is not None and x > limit:
                out[k].append(item)
                armed = False
    return out


def played(
    days: Sequence[Mapping[str, float] | None], limit: float, band: float
) -> list[list[str]]:
    told: dict[str, date] = {}
    out: list[list[str]] = []
    for k, d in enumerate(days):
        new: list[str] = []
        if d is not None:
            told, new = guard.step(told, d, limit, band, D + timedelta(days=k))
        out.append(sorted(new))
    return out


@given(
    st.lists(
        st.none() | st.dictionaries(st.sampled_from("ABC"), st.integers(0, 40), max_size=3),
        max_size=30,
    ),
    st.integers(1, 40),
    st.integers(0, 10),
)
def test_step_is_the_golden_model_on_whole_points(
    days: list[dict[str, int] | None], limit: int, band: int
) -> None:
    assert played(days, limit, band) == golden(days, limit, band)


def test_one_message_on_the_crossing_and_none_inside_the_band() -> None:
    weights = [0.19, 0.20, 0.21, 0.25, 0.199, 0.21, 0.191, 0.21, 0.18, 0.21]
    got = [bool(new) for new in played([{"A": w} for w in weights], 0.20, 0.01)]
    #      below  at   cross  up   band  again band  again  out   cross
    assert got == [False, False, True, False, False, False, False, False, False, True]


def test_the_edges_speak_strictly_above_and_arm_strictly_below() -> None:
    assert played([{"A": 20}, {"A": 21}, {"A": 19}, {"A": 21}], 20, 1) == [[], ["A"], [], []]
    assert played([{"A": 21}, {"A": 18}, {"A": 21}], 20, 1) == [["A"], [], ["A"]]


def test_a_second_item_speaks_a_sold_one_is_armed_and_an_unknown_day_keeps_the_state() -> None:
    days = [{"A": 30}, {"A": 30, "B": 25}, None, {"A": 30, "B": 25}, {"B": 25}, {"A": 30, "B": 25}]
    assert played(days, 20, 1) == [["A"], ["B"], [], [], [], ["A"]]


def test_a_limit_changed_is_read_at_the_next_check() -> None:
    told, new = guard.step({}, {"A": 0.25}, 0.30, 0.01, D)
    assert (told, new) == ({}, [])
    told, new = guard.step(told, {"A": 0.25}, 0.20, 0.01, D)
    assert new == ["A"]
    told, new = guard.step(told, {"A": 0.25}, 0.30, 0.01, D)  # raised: below its band, armed
    assert (told, new) == ({}, [])
    assert guard.step(told, {"A": 0.31}, 0.30, 0.01, D)[1] == ["A"]


def test_the_largest_is_first() -> None:
    assert guard.step({}, {"A": 3, "B": 5, "C": 5}, 1, 0, D)[1] == ["B", "C", "A"]


# US assets


def _held(symbol: str, value: float, account: int = 1, units: float = 1.0) -> alloc.Position:
    groups = alloc.groups_of(symbol, ("stock", None), (("USD", 1.0),), "A")
    return alloc.Position(account, symbol, "USD", value, groups, units, value, tradable=units > 0)


def _cash(value: float, currency: book.Currency, account: int) -> alloc.Position:
    groups = alloc.groups_of(alloc.CASH, None, ((currency, 1.0),), "A")
    return alloc.Position(account, None, currency, value, groups, tradable=True)


def test_us_assets_are_the_american_issuers_held_directly_in_dollars() -> None:
    known = {
        "AAPL": Security("AAPL", "Apple", Issuer("share", "US"), True),
        "SPY": Security("SPY", "SPDR", Issuer("fund", "US"), False),
        "CSPX": Security("CSPX", "iShares", Issuer("fund", "other"), True),  # Irish
        "TEVA": Security("TEVA", "Teva", Issuer("share", "IL"), True),  # in New York, Israeli
    }
    lines = [
        _held("AAPL", 74_000),
        _held("AAPL", 37_000, account=2),
        _held("SPY", 148_000),
        _held("CSPX", 370_000),
        _held("TEVA", 370_000),
        _held("SPY", 999_000, account=3, units=0.0),  # a study fund's basket: the fund's own
        _cash(18_500, "USD", 1),
        _cash(37_000, "USD", 2),  # not marked as a US broker's
        _cash(50_000, "ILS", 1),
    ]
    got = guard.us_assets(lines, known, {1}, 3.7)
    assert [(a.symbol, a.value, a.checked) for a in got.lines] == [
        ("SPY", pytest.approx(40_000), False),
        ("AAPL", pytest.approx(30_000), True),
    ]
    assert got.total == pytest.approx(70_000)
    assert got.cash == pytest.approx(5_000)


# The ledger's health


def _txn(i: int, kind: book.Kind, day: date, account: int = 1, **more: object) -> Txn:
    made = Txn(id=i, account_id=account, day=day, kind=kind, currency="USD")
    return book.normalize(replace(made, **more))


def _prices(last: date, bars: bool = True) -> perf.Prices:
    days = np.array([(last - timedelta(days=k)).toordinal() for k in range(400, -1, -1)])
    close = np.full(len(days), 100.0)
    return perf.Prices(days, close, close, "USD", split_adjusted=bars)


ACCOUNTS = [
    perf.Account(1, "brokerage", "USD"),
    perf.Account(2, "study_fund", "ILS"),
]
OLD = date(2026, 1, 5)


def _health(
    txns: list[Txn], prices: dict[str, perf.Prices], splits: guard.Splits | None = None
) -> list[guard.Issue]:
    played = book.run(txns, lambda _: None)
    return guard.health(ACCOUNTS, txns, played, prices.get, splits or {}, 90, D)


def _buy(i: int, symbol: str, day: date = OLD) -> list[Txn]:
    return [
        _txn(2 * i, "deposit", day, amount=100.0),
        _txn(2 * i + 1, "buy", day, symbol=symbol, units=1.0, amount=100.0),
    ]


def test_a_sound_ledger_has_no_issue() -> None:
    txns = [*_buy(1, "AAA"), *_buy(2, "BBB")]
    fresh = {
        "AAA": _prices(D - timedelta(days=7)),  # a week: a holiday, not a problem
        "BBB": _prices(D - timedelta(days=90), bars=False),
    }
    assert _health(txns, fresh) == []


def test_a_holding_sold_out_needs_no_price() -> None:
    sold = _txn(9, "sell", date(2026, 2, 2), symbol="AAA", units=1.0, amount=100.0)
    assert _health([*_buy(1, "AAA"), sold], {}) == []


def test_prices_missing_or_old_are_one_issue_a_symbol() -> None:
    txns = [*_buy(1, "AAA"), *_buy(2, "BBB"), *_buy(3, "CCC"), *_buy(4, "AAA")]
    old, typed = D - timedelta(days=8), D - timedelta(days=91)
    got = _health(txns, {"AAA": _prices(old), "BBB": _prices(typed, bars=False)})
    assert [(i.kind, i.symbol, i.day) for i in got] == [
        ("stale_price", "AAA", old),
        ("typed_price", "BBB", typed),
        ("no_price", "CCC", None),
    ]
    # The same issue the day after: its key has no day.
    later = _health(txns, {"AAA": _prices(old - timedelta(days=1))})
    assert later[0].key == got[0].key


def test_a_split_not_in_the_ledger_is_an_issue_until_it_is_typed() -> None:
    txns, day = _buy(1, "AAA"), date(2026, 6, 1)
    prices = {"AAA": _prices(D)}
    splits = {"AAA": [(OLD, 2.0), (day, 4.0), (D + timedelta(days=1), 3.0)]}
    (issue,) = _health(txns, prices, splits)  # not the buy's own day, nor one still ahead
    assert (issue.kind, issue.account_id, issue.day, issue.ratio) == ("split", 1, day, 4.0)
    typed = _txn(9, "split", day, symbol="AAA", ratio=4.0)
    assert _health([*txns, typed], prices, splits) == []


def test_a_split_after_everything_was_sold_is_an_issue_too() -> None:
    """The bars of the days it was held are in the split's terms (``performance``)."""
    day = date(2026, 6, 1)
    (buy,) = [t for t in _buy(1, "AAA") if t.kind == "buy"]
    sold = _txn(9, "sell", day - timedelta(days=9), symbol="AAA", units=buy.units, amount=1.0)
    txns = [*_buy(1, "AAA"), sold]
    (issue,) = _health(txns, {}, {"AAA": [(OLD, 2.0), (day, 4.0)]})
    assert (issue.kind, issue.account_id, issue.day) == ("split", 1, day)
    typed = _txn(10, "split", day, symbol="AAA", ratio=4.0)
    assert _health([*txns, typed], {}, {"AAA": [(day, 4.0)]}) == []


def test_a_split_booked_some_days_after_yahoos_day_is_it() -> None:
    txns, day = _buy(1, "AAA"), date(2026, 6, 1)
    prices, splits = {"AAA": _prices(D)}, {"AAA": [(day, 4.0)]}
    late = _txn(9, "split", day + timedelta(days=guard.SPLIT_DAYS), symbol="AAA", ratio=4.0)
    assert _health([*txns, late], prices, splits) == []
    farther = replace(late, day=late.day + timedelta(days=1))
    # A trade between the two days was in the new units, and the late split multiplied it too.
    bought = [_txn(10 + t.id, t.kind, day + timedelta(days=2), symbol=t.symbol, units=t.units,
                   amount=t.amount) for t in _buy(1, "AAA")]  # fmt: skip
    # Another split of the same week: the one typed is not both.
    for rows in ([farther], [late, *bought], [replace(late, ratio=0.25)]):
        assert [i.kind for i in _health([*txns, *rows], prices, splits)] == ["split"]
    assert _health([*txns, replace(late, day=day), *bought], prices, splits) == []


def test_money_taken_out_of_a_fund_is_no_cash_below_zero() -> None:
    fund = _txn(1, "balance", D - timedelta(days=9), account=2, amount=5000.0, currency="ILS")
    out = _txn(2, "withdrawal", D - timedelta(days=5), account=2, amount=900.0, currency="ILS")
    assert _health([fund, out], {}) == []
    # With a basket and no balance typed its value is its deposits: below 0, one is missing.
    basket = perf.Account(2, "study_fund", "ILS", perf.Basket((("AAA", 1.0),)))
    issues = guard.health(
        [basket], [out], book.run([out], lambda _: None), lambda _: None, {}, 90, D
    )
    assert [i.kind for i in issues] == ["cash"]


def test_cash_below_zero_and_an_old_balance() -> None:
    bought = _txn(1, "buy", OLD, symbol="AAA", units=1.0, amount=100.0)
    prices = {"AAA": _prices(D)}
    (cash,) = _health([bought], prices)
    assert (cash.kind, cash.account_id, cash.currency) == ("cash", 1, "USD")
    near = _txn(2, "deposit", OLD, amount=99.5)
    assert _health([bought, near], prices) == []  # half a dollar is rounding
    old, recent = D - timedelta(days=91), D - timedelta(days=90)
    fund = _txn(3, "balance", old, account=2, amount=5000.0, currency="ILS")
    (balance,) = _health([fund], {})
    assert (balance.kind, balance.account_id, balance.day) == ("balance", 2, old)
    assert _health([replace(fund, day=recent)], {}) == []
    assert _health([replace(fund, amount=0.0)], {}) == []  # emptied: nothing to update


# The words


def _reading(
    values: Mapping[GuardRule, guard.Readings | None], issues: Mapping[str, str] | None = None
) -> guard.Reading:
    limits: dict[GuardRule, tuple[float, float]] = {
        "holding": (0.2, 0.01),
        "top5": (0.6, 0.01),
        "us_assets": (guard.US_LIMIT, guard.US_BAND),
        "health": (0.0, 0.0),
    }
    return guard.Reading(values, limits, list(values), issues or {}, {})


def test_the_centres_message_names_items_and_percents_and_no_amount() -> None:
    names = [f"S{k}" for k in range(7)]
    got = guard.said("holding", names, _reading({"holding": dict.fromkeys(names, 0.234)}), D)
    assert got.title == "Portfolio: One holding above 20.00%"
    assert got.body == "S0 23.40%, S1 23.40%, S2 23.40%, S3 23.40%, S4 23.40%, and 2 more"
    top = guard.said("top5", [""], _reading({"top5": {"": 0.7}}), D)
    assert (top.title, top.body) == (
        "Portfolio: The five largest holdings above 60.00% together",
        "70.00%",
    )
    us = guard.said("us_assets", [""], _reading({"us_assets": {"": 61_234.0}}), D)
    assert us.title == "Portfolio: US assets above $60,000"
    assert "61" not in us.body
    assert "not tax advice" in us.body
    issue = guard.Issue("cash", 1, currency="USD")
    words = {issue.key: guard.issue_text(issue, {1: "Broker"})}
    ledger = guard.said("health", [issue.key], _reading({"health": {issue.key: 1.0}}, words), D)
    assert ledger.body == "Broker's USD cash is below 0"


def test_the_key_is_the_same_for_the_same_session_rule_and_items() -> None:
    r = _reading({"holding": {"A": 0.3, "B": 0.25}})
    key = guard.said("holding", ["A", "B"], r, D).key
    assert key == guard.said("holding", ["B", "A"], r, D).key
    assert key != guard.said("holding", ["A"], r, D).key
    assert key != guard.said("holding", ["A", "B"], r, D + timedelta(days=1)).key
    assert len(key) <= 128


# The daily service


class World:
    """A service on a clock and a portfolio the test moves."""

    def __init__(self) -> None:
        self.now = CLOSE + 1800
        self.saved: str | None = None
        self.ready = True
        self.reading: guard.Reading | None = _reading({"holding": {"AAA": 0.25}})
        self.refreshed: list[tuple[date, float]] = []
        self.sessions: list[date] = []
        self.said: list[guard.Said] = []
        self.fail = False
        self.guard = guard.GuardService(
            lambda: self.saved,
            self._save,
            self._refresh,
            self._read,
            self.said.extend,
            clock=lambda: self.now,
            thread=False,
        )

    def _save(self, state: str) -> None:
        if self.fail:
            raise OSError("locked")
        self.saved = state

    def _refresh(self, session: date, since: float) -> bool:
        self.refreshed.append((session, since))
        return self.ready

    def _read(self, session: date, splits: guard.Splits) -> guard.Reading | None:
        self.sessions.append(session)
        return self.reading


def test_the_check_runs_once_a_session_half_an_hour_after_the_close() -> None:
    w = World()
    w.now = CLOSE + 1799
    assert w.guard.step() == 1  # the session before, never checked
    assert w.sessions == [date(2026, 12, 18)]
    w.now = CLOSE + 1800
    assert w.guard.step() == 0  # Monday's: still above, already told
    assert w.sessions[-1] == D
    assert w.refreshed[-1] == (D, CLOSE + 1800)
    w.now += 900
    assert w.guard.step() == 0
    assert len(w.sessions) == 2  # nothing read again
    assert w.guard.state().told == {"holding": {"AAA": date(2026, 12, 18)}}


def test_after_days_off_the_last_session_is_checked_once() -> None:
    w = World()
    w.guard.step()
    w.now = CLOSE + 9 * 86400  # 30 December, before its close
    w.guard.step()
    w.guard.step()
    assert w.sessions == [D, date(2026, 12, 29)]


def test_a_bar_not_here_yet_waits_three_hours_and_no_more() -> None:
    w = World()
    w.ready = False
    assert w.guard.step() == 0
    assert w.guard.state().checked is None
    w.now = CLOSE + 3 * 3600
    assert w.guard.step() == 1
    assert w.guard.state().checked == D


def test_a_check_by_hand_before_the_closes_are_here_leaves_the_daily_one() -> None:
    w = World()
    on = w.reading
    assert on is not None
    w.now, w.reading = CLOSE + 300, replace(on, values={"holding": {"AAA": 0.1}})
    assert w.guard.step(now=True) == 0  # by yesterday's closes
    assert w.guard.state().checked is None
    w.now, w.reading = CLOSE + 1800, on
    assert w.guard.step() == 1
    assert w.guard.step() == 0
    assert w.sessions == [D, D]
    w.ready = False  # by hand with no network: what the daily check read stays read
    assert w.guard.step(now=True) == 0
    assert w.guard.state().checked == D


def test_a_state_not_saved_says_the_same_again_with_the_same_key() -> None:
    w = World()
    w.fail = True
    with pytest.raises(OSError, match="locked"):
        w.guard.step()
    w.fail = False
    assert w.guard.step() == 1
    first, second = w.said
    assert first.key == second.key  # the centre and the outbox write a key once


def test_a_rule_switched_off_forgets_and_speaks_when_it_is_on_again() -> None:
    w = World()
    on = w.reading
    assert on is not None
    assert w.guard.step() == 1
    w.reading = replace(on, speaks=[])
    assert w.guard.step(now=True) == 0
    assert w.guard.state().told == {}
    w.reading = on
    assert w.guard.step(now=True) == 1


def test_a_rule_with_no_numbers_keeps_its_state() -> None:
    w = World()
    on = w.reading
    assert on is not None
    w.guard.step()
    w.reading = replace(on, values={"holding": None})
    w.guard.step(now=True)
    w.reading = on
    assert w.guard.step(now=True) == 0


def test_an_empty_ledger_is_checked_so_the_first_rows_typed_do_not_speak() -> None:
    w = World()
    w.reading = None
    assert w.guard.step() == 0
    assert w.guard.state().checked == D
    w.reading = _reading({"holding": {"AAA": 1.0}})
    w.now += 900
    assert w.guard.step() == 0
    assert w.said == []


def test_the_telegram_text_is_given_a_count_and_nothing_else() -> None:
    assert guard.telegram_text(1) == "ChartLab: a portfolio rule was crossed. Open ChartLab to see."
    assert guard.telegram_text(2) == (
        "ChartLab: 2 portfolio rules were crossed. Open ChartLab to see."
    )
