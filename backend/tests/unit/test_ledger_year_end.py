"""RM2 (ADR 0222): the units bought again near a loss against a unit-by-unit golden model, what a
sale's loss does to its year against a scalar one, and the year's last days."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from app.data.issuers import Issuer
from app.ledger import book, tax
from app.ledger import bought_back as bb
from app.ledger.allocation import Terms
from app.ledger.book import Kind, Piece, Txn, normalize
from app.ledger.sale import Seller
from app.ledger.year_end import days_left, losing_lots, safe_day, saved, settle_days
from app.planner.capital_gains import LAW, LENIENT, STRICT, LossRules

DAY = date(2026, 6, 15)
NOMINAL = tax.Indexes(lambda _: 1.0, None, "nominal")
IL = Issuer("share", "IL")


def _on(offset: int, kind: Kind, units: float, amount: float, account: int = 1) -> Txn:
    return normalize(Txn(0, account, DAY + timedelta(days=offset), kind, "ILS", "A", units, amount))


def _rows(txns: list[Txn], exempt: frozenset[int] = frozenset()) -> list[bb.Row]:
    sold = book.run(txns, lambda _: 1.0).sold
    return [bb.Row(p, tax.taxable_ils(p, NOMINAL), False, p.account_id in exempt) for p in sold]


def _shares(txns: list[Txn], days: int = 7, exempt: frozenset[int] = frozenset()) -> list[float]:
    return bb.BuyBacks(txns, "mark", days).shares(_rows(txns, exempt))


#: 100 units bought long ago for 1,000 and sold for 600.
OLD = [_on(-300, "buy", 100, 1000), _on(0, "sell", 100, 600)]


@pytest.mark.parametrize(
    ("offset", "share"), [(-8, 0), (-7, 1), (-1, 1), (0, 1), (1, 1), (7, 1), (8, 0)]
)
def test_a_buy_within_the_days_before_or_after_puts_the_loss_at_risk(
    offset: int, share: float
) -> None:
    """Both ends are in; in another account the buy before is not the lot sold."""
    assert _shares([*OLD, _on(offset, "buy", 100, 600, account=2)]) == [share]


def test_the_share_is_of_the_units_bought_again() -> None:
    assert _shares([*OLD, _on(3, "buy", 10, 60)]) == [pytest.approx(0.1)]
    assert _shares([*OLD, _on(3, "buy", 70, 60), _on(5, "buy", 70, 60)]) == [1]


def test_a_lot_bought_and_sold_inside_the_days_is_no_buy_back() -> None:
    assert _shares([_on(-3, "buy", 100, 1000), _on(0, "sell", 100, 600)]) == [0]
    # Nor is what is left of the same purchase.
    assert _shares([_on(-3, "buy", 100, 1000), _on(0, "sell", 40, 240)]) == [0]
    # Two lots of the week, both sold; and the second one kept.
    both = [_on(-4, "buy", 50, 500), _on(-2, "buy", 50, 500)]
    assert _shares([*both, _on(0, "sell", 100, 600)]) == [0, 0]
    assert _shares([*both, _on(0, "sell", 50, 300)]) == [1]
    # Another account's purchase of the same day is a purchase of its own.
    assert _shares([*both, _on(-4, "buy", 50, 500, account=2), _on(0, "sell", 100, 600)]) == [1, 0]


def test_a_gain_is_never_at_risk_and_an_exempt_account_only_buys() -> None:
    gain = [_on(-300, "buy", 100, 100), _on(0, "sell", 100, 600), _on(2, "buy", 100, 600)]
    assert _shares(gain) == [0]
    fund = frozenset({2})
    assert _shares([*OLD, _on(2, "buy", 100, 600, account=2)], exempt=fund) == [1]
    mine = [*OLD, _on(2, "buy", 100, 600)]
    theirs = [_on(-300, "buy", 100, 1000, account=2), _on(1, "sell", 100, 600, account=2)]
    assert _shares([*mine, *theirs], exempt=fund) == [1, 0]


def test_a_unit_bought_replaces_one_unit_sold() -> None:
    txns = [
        _on(-300, "buy", 200, 2000),
        _on(0, "sell", 100, 600),
        _on(1, "sell", 100, 600),
        _on(3, "buy", 100, 600),
    ]
    assert _shares(txns) == [1, 0]


@dataclass(eq=False)
class Unit:
    account: int
    bought: date
    cost: float
    sold: date | None = None
    used: bool = False


def _golden(txns: list[Txn], days: int) -> list[int]:
    """Unit by unit, one buy a day in an account: a unit sold at a loss takes the last unit of the
    earliest purchase in reach that is still held after its sale, is not its own purchase and has
    replaced nothing yet. The units matched of each lot of each sale."""
    units: list[Unit] = []
    pieces: list[tuple[date, float, list[Unit]]] = []
    for t in book.ordered(txns):
        n, price = int(t.units or 0), (t.amount or 0.0) / (t.units or 1.0)
        if t.kind == "buy":
            units += [Unit(t.account_id, t.day, price) for _ in range(n)]
            continue
        taken = [u for u in units if u.sold is None and u.account == t.account_id][:n]
        for u in taken:
            u.sold = t.day
        days_sold = sorted({u.bought for u in taken})
        pieces += [(t.day, price, [u for u in taken if u.bought == d]) for d in days_sold]
    out = [0] * len(pieces)
    # A day's largest loss a unit takes first, whatever the order the sales were typed in.
    order = sorted(
        range(len(pieces)), key=lambda i: (pieces[i][0], pieces[i][1] - _cost(pieces[i]))
    )
    for i in order:
        day, price, part = pieces[i]
        matched = 0
        for _ in part if price < part[0].cost else []:
            free = [
                u
                for u in units
                if abs((u.bought - day).days) <= days
                and (u.account, u.bought) != (part[0].account, part[0].bought)
                and not u.used
                and (u.sold is None or u.sold > day)
            ]
            if free:
                first = min((u.bought, u.account) for u in free)
                [u for u in free if (u.bought, u.account) == first][-1].used = True
                matched += 1
        out[i] = matched
    return out


def _cost(piece: tuple[date, float, list[Unit]]) -> float:
    return sum(u.cost for u in piece[2]) / len(piece[2])


def _trades(events: list[tuple[int, bool, int, int, int]]) -> list[Txn]:
    """Each a day, a buy or a sell, its units, its price and its account; none sells more than is
    held."""
    txns: list[Txn] = []
    held = {1: 0, 2: 0}
    for offset, buy, units, price, account in sorted(events, key=lambda e: (e[0], not e[1])):
        n = units if buy else min(units, held[account])
        if n == 0:
            continue
        held[account] += n if buy else -n
        txns.append(_on(offset, "buy" if buy else "sell", n, n * price, account))
    return txns


@given(
    st.lists(
        st.tuples(
            st.integers(0, 8),
            st.booleans(),
            st.integers(1, 6),
            st.sampled_from([5, 10, 20]),
            st.integers(1, 2),
        ),
        max_size=14,
        unique_by=lambda e: (e[0], e[1], e[4]),
    ),
    st.integers(0, 4),
)
# Two sales of a day with the same loss a unit, one of a lot sold in thirds (nightly, 2026-12-24).
@example(
    [
        (0, False, 1, 5, 1),
        (0, True, 1, 10, 2),
        (0, True, 3, 10, 1),
        (2, True, 1, 5, 1),
        (3, False, 1, 5, 2),
        (3, False, 1, 5, 1),
    ],
    1,
)
def test_the_shares_are_the_unit_by_unit_model(
    events: list[tuple[int, bool, int, int, int]], days: int
) -> None:
    txns = _trades(events)
    got = [s * r.piece.units for s, r in zip(_shares(txns, days), _rows(txns), strict=True)]
    assert got == pytest.approx(_golden(txns, days), abs=1e-9)


def test_each_rule_counts_a_loss_at_risk_its_own_way() -> None:
    """60 of the 100 units bought again: 240 of the 400 lost."""
    txns = [*OLD, _on(3, "buy", 60, 360)]
    rows = _rows(txns)
    got = {r: bb.BuyBacks(txns, r, 7).counted(rows) for r in ("count", "mark", "exclude")}
    whole: list[tax.Sold] = [(DAY, -400, False)]
    assert got["count"] == bb.Counted(whole, whole, whole, [])
    assert got["mark"].sold == got["mark"].whole == got["exclude"].whole == whole
    assert got["mark"].risks == [("A", DAY, pytest.approx(240))]
    assert got["exclude"].sold == got["mark"].without == [(DAY, pytest.approx(-160), False)]
    assert got["exclude"].at_risk == got["mark"].at_risk == pytest.approx(240)
    assert [bb.rule_of(m) for m in (LAW, STRICT, LENIENT, LossRules(set_off=False))] == [
        "mark",
        "exclude",
        "count",
        "exclude",
    ]
    # A mix of the user's own is the law's.
    assert bb.rule_of(LossRules(carry=False)) == "mark"
    # Strict with a rule that says nothing while no loss is set against the dividends.
    for idle in (replace(STRICT, funds=True), replace(STRICT, pro_rata_credit=True)):
        assert bb.rule_of(idle) == "exclude"


def test_a_sale_tried_out_stands_on_the_ones_made_before_it() -> None:
    """The unit bought again already replaced one of a recorded sale."""
    txns = [_on(-300, "buy", 20, 200), _on(-1, "sell", 10, 50), _on(0, "buy", 10, 50)]
    backs, before = bb.BuyBacks(txns, "mark", 7), _rows(txns)
    piece = Piece(1, "A", "ILS", DAY, DAY - timedelta(days=300), 10, 50, 100, 100)
    row = bb.Row(piece, -50.0, False)
    assert backs.counted([row]).at_risk == 50
    assert backs.counted([row], before).at_risk == 0


def test_selling_the_units_that_replaced_a_loss_counts_it_again() -> None:
    """Not counted, until the 100 units bought three days before are sold on the same day too."""
    rows = _rows([*OLD, _on(-3, "buy", 100, 600, account=2), _on(0, "sell", 100, 600, account=2)])
    recorded, sale = rows[:1], rows[1:]
    strict = bb.BuyBacks([*OLD, _on(-3, "buy", 100, 600, account=2)], "exclude", 7)
    assert strict.counted(recorded).sold == [(DAY, 0, False)]
    assert strict.counted(sale, recorded).sold == [(DAY, -400, False), (DAY, 0, False)]
    marked = bb.BuyBacks(strict.txns, "mark", 7)  # it was counted all along
    assert marked.counted(sale, recorded).sold == [(DAY, 0, False)]


# What a loss does to its year


def _year(gain: float, dividends: float, carried: float, rules: LossRules = LAW) -> tax.Taxed:
    paid = [tax.Dividend(DAY, dividends, 0.25 * dividends, 0.25, IL)] if dividends else []
    before = (carried, 2026) if carried else None
    return tax.Taxed([(DAY, gain, False)], paid, [], before, 0.25, 0.25, rules)


def test_two_losses_together_save_less_than_each_alone() -> None:
    """The worked example of the guide: a gain of 20,000 owes 5,000."""
    year = _year(20_000, 0, 0)
    a, b = saved(year, 2026, [(DAY, -12_000, False)]), saved(year, 2026, [(DAY, -15_000, False)])
    assert (a.saving, b.saving) == (3000, 3750)
    both = saved(year, 2026, [(DAY, -12_000, False), (DAY, -15_000, False)])
    assert (both.loss, both.saving, both.used, both.left) == (27_000, 5000, 20_000, 7000)


def test_a_loss_abroad_is_spent_on_income_from_there_first() -> None:
    """An American loss of 10,000, an Israeli gain of 10,000 and an American dividend of 4,000 with
    25% withheld there: 4,000 of the loss save nothing."""
    abroad = tax.Dividend(DAY, 4000, 1000, 0.0, Issuer("share", "US"))
    year = tax.Taxed([(DAY, 10_000, False)], [abroad], [], None, 0.25, 0.25)
    got = saved(year, 2026, [(DAY, -10_000, True)])
    assert (got.saving, got.used, got.left) == (1500, 10_000, 0)


def test_with_no_carry_the_rest_is_left_all_the_same() -> None:
    got = saved(_year(1000, 0, 0, LossRules(carry=False)), 2026, [(DAY, -5000, False)])
    assert (got.saving, got.used, got.left) == (250, 1000, 4000)
    none = saved(_year(1000, 0, 0, LossRules(set_off=False)), 2026, [(DAY, -5000, False)])
    assert (none.saving, none.used, none.left) == (0, 0, 5000)


amounts = st.floats(0, 1e6, allow_nan=False)


def _by_hand(gain: float, dividends: float, carried: float, loss: float) -> tuple[float, float]:
    """The year's tax less the dividend tax returned, and what no one used."""
    net = gain - loss
    if net >= 0:
        used = min(net, carried)
        return 0.25 * (net - used), carried - used
    back = min(-net, dividends)
    return -0.25 * back, carried + (-net - back)


@given(amounts, amounts, amounts, st.lists(st.floats(1, 1e6), min_size=1, max_size=4))
def test_the_joint_saving_is_the_scalar_models(
    gain: float, dividends: float, carried: float, losses: list[float]
) -> None:
    year = _year(gain, dividends, carried)
    got = saved(year, 2026, [(DAY, -x, False) for x in losses])
    before, after = (_by_hand(gain, dividends, carried, x) for x in (0.0, sum(losses)))
    assert got.saving == pytest.approx(before[0] - after[0], abs=1e-6)
    assert got.left == pytest.approx(after[1] - before[1], abs=1e-6)
    assert got.used + got.left == pytest.approx(sum(losses))
    alone = [saved(year, 2026, [(DAY, -x, False)]).saving for x in losses]
    assert max(alone) - 1e-6 <= got.saving <= 0.25 * (gain + dividends) + 1e-6
    if carried == 0.0:
        assert got.saving <= sum(alone) + 1e-6


def test_with_a_carried_loss_two_that_save_nothing_alone_can_save_together() -> None:
    """A carried loss of 1,000 already covers the gain; the second loss reaches the dividends."""
    year = _year(1000, 1000, 1000)
    alone = saved(year, 2026, [(DAY, -1000, False)])
    assert (alone.saving, alone.left) == (0, 1000)
    both = saved(year, 2026, [(DAY, -1000, False), (DAY, -1000, False)])
    assert (both.saving, both.used, both.left) == (250, 1000, 1000)


# The lots at a loss


def _seller(*lots: tuple[int, float, float]) -> Seller:
    """Lots of (days before today, units, cost)."""
    held = book.Holding(
        1, "A", "ILS", [book.Lot(DAY - timedelta(days=d), u, c, c) for d, u, c in lots]
    )
    return Seller(held, Terms("ILS", 0.0, 0.01, False), NOMINAL, DAY, 1.0)


def test_the_lots_at_a_loss_are_sold_alone_and_say_whether_they_are_the_oldest() -> None:
    seller = _seller((900, 10, 100), (500, 20, 1000), (100, 5, 60))
    got = losing_lots(seller, seller.sell(35, 20))
    assert got is not None
    assert (got.sale.units, got.oldest) == (20, False)
    # 20 units at 20 less a 1% fee, that cost 1,000.
    assert [v for _, v in got.sale.pieces] == [pytest.approx(396 - 1000)]
    first = _seller((900, 10, 1000), (500, 20, 100))
    oldest = losing_lots(first, first.sell(30, 20))
    assert oldest is not None
    assert (oldest.sale.units, oldest.oldest) == (10, True)


@pytest.mark.parametrize("lots", [((9, 1, 1),), ((9, 1, 99),), ((9, 1, 99), (8, 1, 98))])
def test_a_holding_all_up_or_all_down_has_no_lots_apart(
    lots: tuple[tuple[int, float, float], ...],
) -> None:
    seller = _seller(*lots)
    assert losing_lots(seller, seller.sell(seller.held.units, 20)) is None


# The year's last days


@pytest.mark.parametrize(
    ("year", "month", "day"),
    [
        (2022, 12, 29),  # 31 December is a Saturday: Friday settles in January
        (2026, 12, 30),  # a Thursday
        (2027, 12, 30),  # a Friday
        (2028, 12, 28),  # a Sunday
        (2029, 12, 28),  # a Monday: the Friday before
    ],
)
def test_the_last_day_that_settles_inside_the_year(year: int, month: int, day: int) -> None:
    assert safe_day(year) == date(year, month, day)


@pytest.mark.parametrize(
    ("symbol", "year", "day"),
    [
        ("CSPX.L", 2026, 29),  # two business days: Tuesday, Wednesday, Thursday the 31st
        ("VWCE.DE", 2026, 29),
        ("cspx.l", 2023, 27),  # 31 December is a Sunday
        ("CSPX.L", 2027, 30),  # one day from 11 October 2027
        ("AAPL", 2026, 30),
        ("TEVA.TA", 2026, 30),
        ("BRK.B", 2026, 30),  # a class of shares, not an exchange
    ],
)
def test_a_sale_in_europe_settles_a_day_later_until_october_2027(
    symbol: str, year: int, day: int
) -> None:
    assert safe_day(year, settle_days(symbol, year)) == date(year, 12, day)


def test_the_days_left() -> None:
    days = [date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 31), date(2027, 1, 1)]
    assert [days_left(d) for d in days] == [31, 30, 0, 364]


@pytest.mark.parametrize("n", [100, 1e11])  # a coin's unit can be worth a billionth of a shekel
@pytest.mark.parametrize("first", [0, 1])
def test_the_order_two_sales_of_a_day_were_typed_in_changes_nothing(first: int, n: float) -> None:
    """RM11's review: 100 bought again beside two losses of the day, 8,000 and 100, were matched
    with the one typed first. The larger loss a unit is the one at risk."""
    big = _on(-300, "buy", n, 9000, account=1), _on(0, "sell", n, 1000, account=1)
    small = _on(-300, "buy", n, 1100, account=2), _on(0, "sell", n, 1000, account=2)
    typed = [*big, *small] if first == 0 else [*small, *big]
    txns = [*typed, _on(-3, "buy", n, 1000, account=3)]
    sold = [(r.piece.account_id, s) for r, s in zip(_rows(txns), _shares(txns), strict=True)]
    assert sorted(sold) == [(1, 1), (2, 0)]
