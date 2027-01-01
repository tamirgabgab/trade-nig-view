"""TX3 (ADR 0311): ``POST /api/ledger/wait`` against sales worked out by hand, against Simulate
sale's two columns and the tax papers' advance, and that no amount that exists moves with it."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.errors import DataUnavailableError
from app.ledger.tax import Income, Taxed
from app.macro.service import MacroService
from tests.api.rich_ledger import account, add, ok, put, rich_client, tax_settings, write_ledger

__all__ = ["rich_client"]


def _on(monkeypatch: pytest.MonkeyPatch, day: str) -> None:
    monkeypatch.setattr("app.api.ledger_allocation.israel_today", lambda: date.fromisoformat(day))


def _wait(client: TestClient, **body: Any) -> Any:
    got = client.post("/api/ledger/wait", json=body)
    assert got.status_code == 200, got.text
    return got.json()


def _hold(client: TestClient, a: int, symbol: str, cost: float, price: float) -> None:
    """100 units bought for ``cost`` in 2025, whose price typed is ``price``."""
    add(client, a, "2025-02-03", "buy", symbol=symbol, units=100, amount=cost)
    put(client, f"prices/{symbol}", {"day": "2026-01-02", "price": price})


def _gain(client: TestClient, a: int, gain: float, day: str = "2026-02-04") -> None:
    add(client, a, "2025-02-03", "buy", symbol="WON", units=100, amount=10_000)
    add(client, a, day, "sell", symbol="WON", units=100, amount=10_000 + gain)


def test_a_loss_by_hand(rich_client: TestClient) -> None:
    """30,000 of gains this year; 100 units that cost 80,000 are worth 60,000. Sold now the loss
    takes 5,000 off; in January nothing, unless a gain comes: then the same. With no gain the price
    must rise by 50 to 650, a shekel a shekel."""
    tax_settings(rich_client, tax_base="nominal")
    bank = account(rich_client, "Bank")
    _gain(rich_client, bank, 30_000)
    _hold(rich_client, bank, "DOWN", 80_000, 600)
    got = _wait(rich_client)
    (line,) = got["lines"]
    now = line["now"]
    assert (line["symbol"], line["units"], line["price"], line["late"]) == ("DOWN", 100, 600, False)
    assert (now["gross"], now["tax"], now["unused"]) == (60_000, pytest.approx(-5_000), 0)
    assert now["stays"] == pytest.approx(65_000)
    (day,) = line["days"]
    assert (day["turn"], day["day"], day["days"]) == ("year", "2027-01-01", 38)
    assert day["last"] is None  # no exchange is known: ask the bank
    assert (day["later"]["tax"], day["later"]["unused"]) == (0, 20_000)
    assert (day["worth"], day["worth_used"]) == (pytest.approx(-5_000), pytest.approx(0))
    assert (day["even"], day["even_used"]) == (pytest.approx(650), 600)
    assert (day["past"], day["put_off"], got["rate_pct"]) == (None, None, None)
    assert got["advances"] is False

    # With losses not carried on, the other end is the same one.
    tax_settings(rich_client, losses={"carry": False})
    (line,) = _wait(rich_client)["lines"]
    assert line["days"][0]["worth_used"] == line["days"][0]["worth"] == pytest.approx(-5_000)


def test_the_surtax_and_next_years_income(rich_client: TestClient) -> None:
    """600,000 a year and 300,000 of gains: a gain of 40,000 more pays 3% of it now and nothing of
    it in January, so the price may fall by 1,200 / 75 = 16. With 900,000 next year it pays there
    too. Neither field moves an amount of any other page."""
    tax_settings(rich_client, tax_base="nominal", incomes_ils={2026: 600_000})
    bank = account(rich_client, "Bank")
    _gain(rich_client, bank, 300_000)
    _hold(rich_client, bank, "UP", 60_000, 1_000)
    pages = ("tax-year", "income", "if-sold", "costs", "decisions")
    before = [ok(rich_client, p) for p in pages]
    (line,) = _wait(rich_client)["lines"]
    (day,) = line["days"]
    assert (line["now"]["tax"], day["later"]["tax"]) == (
        pytest.approx(11_200),
        pytest.approx(10_000),
    )
    assert day["worth"] == day["worth_used"] == pytest.approx(1_200)
    assert day["even"] == day["even_used"] == pytest.approx(984)

    tax_settings(
        rich_client,
        incomes_ils={2026: 600_000, 2027: 900_000},
        wait_inflation_pct=3,
        wait_rate_pct=4,
        max_wait_days=9,
    )
    assert [ok(rich_client, p) for p in pages] == before
    tax_settings(rich_client, wait_inflation_pct=0, max_wait_days=365)
    got = _wait(rich_client)
    assert (got["lines"], got["next_income"]) == ([], 900_000)
    (line,) = _wait(rich_client, holding={"account_id": bank, "symbol": "up"})["lines"]
    assert line["days"] == []  # asked for by name: it is there, and nothing changes it


@pytest.mark.parametrize("income", [0, 600_000, 700_000, 900_000])
def test_later_gains_save_what_they_would_have_paid(rich_client: TestClient, income: float) -> None:
    """100,000 of gains this year, and 100 units that cost 60,000 are worth 20,000. Gains next
    year of the 40,000 lost would pay a quarter, and 3% more of what passes the surtax's threshold:
    at 900,000 a year the loss saves the same 11,200 on both sides (ADR 0312). Against the tax of
    the two years, counted whole."""
    tax_settings(rich_client, tax_base="nominal", incomes_ils={2026: income} if income else {})
    bank = account(rich_client, "Bank")
    _gain(rich_client, bank, 100_000)
    _hold(rich_client, bank, "DOWN", 60_000, 200)
    (line,) = _wait(rich_client)["lines"]
    (day,) = line["days"]
    this, after = date(2026, 11, 24), date(2027, 1, 1)
    typed = [Income(income, 2026)] if income else []

    def two_years(loss: date, later_gain: float) -> float:
        sold = [(this, 100_000.0, False), (loss, -40_000.0, False), (after, later_gain, False)]
        whole = Taxed(sold, [], [], None, 0.25, 0.25, incomes=typed)
        return whole.year(2026).due + whole.year(2027).due

    for key, gain in (("worth", 0.0), ("worth_used", 40_000.0)):
        assert day[key] == pytest.approx(two_years(this, gain) - two_years(after, gain)), key
    if income == 900_000:
        assert (day["worth"], day["worth_used"]) == (pytest.approx(-11_200), pytest.approx(0))
        assert (day["even"], day["even_used"]) == (pytest.approx(312), 200)


def test_today_and_january_are_simulate_sales(rich_client: TestClient) -> None:
    """Every holding with a tax, whole and in part, to the agora: one engine."""
    ids = write_ledger(rich_client)
    tax_settings(rich_client, incomes_ils={2026: 710_000}, min_saving_ils=0)
    _gain(rich_client, ids["Bank"], 200_000)
    lines = _wait(rich_client)["lines"]
    assert len(lines) >= 3
    seen = 0
    for line in lines:
        key = {"account_id": line["account_id"], "symbol": line["symbol"]}
        for units in (line["held"], line["held"] / 2):
            (mine,) = _wait(rich_client, holding=key, units=units)["lines"]
            sale = rich_client.post("/api/ledger/sale", json={**key, "units": units}).json()
            january = [d["later"] for d in mine["days"] if d["turn"] == "year"]
            for side, its in [(mine["now"], sale["now"]), *((j, sale["january"]) for j in january)]:
                assert side["gross"] == pytest.approx(sale["gross_ils"], abs=0.005)
                assert side["fee"] == pytest.approx(sale["fee_ils"], abs=0.005)
                assert side["tax"] == pytest.approx(its["tax"], abs=0.005)
                # Here a saving is in what stays.
                assert side["stays"] == pytest.approx(its["net"] - min(its["tax"], 0), abs=0.005)
                seen += 1
    assert seen > 2 * len(lines)  # both columns, not the first alone


@pytest.mark.parametrize("base", ["law", "nominal"])
def test_an_advance_put_off_past_july(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch, base: str
) -> None:
    """A broker that withholds nothing, in March: the advance a sale today adds is what the tax
    papers say once it is made, by the law whatever the base; past 1 July it is due on 31
    January."""
    _on(monkeypatch, "2026-03-10")
    monkeypatch.setattr("app.api.ledger_papers.israel_today", lambda: date(2026, 3, 10))
    tax_settings(rich_client, wait_rate_pct=4, tax_base=base)
    broker = account(rich_client, "Broker")
    put(rich_client, f"accounts/{broker}/terms", {"tax_withheld": False})
    _gain(rich_client, broker, -3_000)
    _hold(rich_client, broker, "UP", 60_000, 1_000)
    (line,) = _wait(rich_client)["lines"]
    half, year = line["days"]
    assert (half["turn"], half["day"], half["last"]) == ("half", "2026-07-01", "2026-06-30")
    assert (line["now"]["advance_due"], half["later"]["advance_due"]) == (
        "2026-07-31",
        "2027-01-31",
    )
    assert half["worth"] == pytest.approx(0)
    assert (half["even"], half["past"]) == (1_000, None)
    assert year["later"]["advance_due"] == "2027-07-31"
    add(rich_client, broker, "2026-03-10", "sell", symbol="UP", units=100, amount=100_000)
    first = ok(rich_client, "tax-papers", year=2026)["halves"][0]["advance"]
    assert 0 < first < 0.25 * (40_000 - 3_000)  # the cost raised by the index
    assert line["now"]["advance"] == half["later"]["advance"] == pytest.approx(first)
    assert half["put_off"] == pytest.approx(first * (1.04 ** (184 / 365) - 1))
    assert year["put_off"] == pytest.approx(first * 0.04)


@pytest.mark.parametrize(
    ("made", "price", "how", "now", "later"),
    [
        # The first half's loss covers a gain of that half alone: past 1 July it is paid on.
        (-50_000, 1_100, "strict", 0, 12_500),
        (-50_000, 1_100, "guidance", 0, 0),
        # A loss takes 5,000 off the advance of its half's gains, and nothing off a half of none.
        (30_000, 400, "guidance", -5_000, 0),
    ],
)
def test_the_advance_of_the_two_sides(
    rich_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    made: float,
    price: float,
    how: str,
    now: float,
    later: float,
) -> None:
    """In the same tax year a sale past 1 July leaves as much, and may add another advance."""
    _on(monkeypatch, "2026-03-10")
    tax_settings(rich_client, advance_losses=how, wait_rate_pct=4)
    broker = account(rich_client, "Broker")
    put(rich_client, f"accounts/{broker}/terms", {"tax_withheld": False})
    add(rich_client, broker, "2026-03-01", "buy", symbol="HELD", units=100, amount=60_000)
    put(rich_client, "prices/HELD", {"day": "2026-03-10", "price": price})
    add(rich_client, broker, "2026-03-01", "buy", symbol="WON", units=100, amount=100_000)
    add(rich_client, broker, "2026-03-02", "sell", symbol="WON", units=100, amount=100_000 + made)
    days = {d["turn"]: d for x in _wait(rich_client)["lines"] for d in x["days"]}
    if now == later:
        assert "half" not in days
        return
    (line,) = _wait(rich_client)["lines"]
    half = days["half"]
    assert line["now"]["advance"] == pytest.approx(now, abs=1)
    assert half["later"]["advance"] == pytest.approx(later, abs=1)
    assert (half["worth"], half["put_off"]) == (pytest.approx(0, abs=0.005), 0)


@pytest.mark.parametrize(("how", "taxed"), [("guidance", 30_000), ("lenient", 10_000)])
def test_a_banks_loss_that_counts_again(rich_client: TestClient, how: str, taxed: float) -> None:
    """Under "Not counted", selling the units that replaced a loss lets it count again. The loss is
    of an account with tax withheld, so only "lenient" takes it off the broker's advance, which is
    what the tax papers say once the sale is made."""
    tax_settings(rich_client, bought_back="exclude", advance_losses=how, wait_rate_pct=4)
    bank, broker = account(rich_client, "Bank"), account(rich_client, "Broker")
    put(rich_client, f"accounts/{broker}/terms", {"tax_withheld": False})
    add(rich_client, bank, "2025-02-03", "buy", symbol="DOWN", units=100, amount=80_000)
    add(rich_client, broker, "2026-11-21", "buy", symbol="DOWN", units=100, amount=30_000)
    add(rich_client, bank, "2026-11-24", "sell", symbol="DOWN", units=100, amount=60_000)
    put(rich_client, "prices/DOWN", {"day": "2026-11-24", "price": 600})
    key = {"account_id": broker, "symbol": "DOWN"}
    (line,) = _wait(rich_client, holding=key)["lines"]
    assert line["now"]["tax"] == pytest.approx(0.25 * (30_000 - 20_000))  # the year has both
    assert line["now"]["advance"] == pytest.approx(0.25 * taxed)
    add(rich_client, broker, "2026-11-24", "sell", symbol="DOWN", units=100, amount=60_000)
    papers = rich_client.get("/api/ledger/tax-papers?year=2026").json()
    assert papers["halves"][1]["advance"] == pytest.approx(line["now"]["advance"])


def test_the_bank_of_israels_rate_or_none(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _on(monkeypatch, "2026-03-10")
    broker = account(rich_client, "Broker")
    put(rich_client, f"accounts/{broker}/terms", {"tax_withheld": False})
    _hold(rich_client, broker, "UP", 60_000, 1_000)
    tax_settings(rich_client, min_saving_ils=0)
    got = _wait(rich_client)
    assert got["advances"] is True
    assert got["rate_pct"] > 0
    assert got["lines"][0]["days"][0]["put_off"] > 0
    real = MacroService.get

    def no_rate(self: MacroService, name: str, *a: Any, **k: Any) -> Any:
        if name == "boi_rate":
            raise DataUnavailableError("down")
        return real(self, name, *a, **k)

    monkeypatch.setattr(MacroService, "get", no_rate)
    got = _wait(rich_client, holding={"account_id": broker, "symbol": "UP"})
    assert got["rate_pct"] is None
    assert all(d["put_off"] is None for d in got["lines"][0]["days"])
    assert any("No Bank of Israel rate" in w for w in got["warnings"])


@pytest.mark.parametrize("rule", ["mark", "exclude", "count"])
def test_a_loss_bought_again_waits_its_days_out(rich_client: TestClient, rule: str) -> None:
    """Bought again three days ago in another account, 7 days' caution: from the 8th day after that
    buy the loss is no longer at risk, and if it is refused today, waiting until then is worth what
    it saves. A fall makes the loss larger, which saves a quarter of it too."""
    tax_settings(rich_client, tax_base="nominal", bought_back=rule)
    bank = account(rich_client, "Bank")
    _gain(rich_client, bank, 30_000)
    _hold(rich_client, bank, "DOWN", 80_000, 600)
    other = account(rich_client, "Other")
    add(rich_client, other, "2026-11-21", "buy", symbol="DOWN", units=100, amount=60_000)
    (line,) = _wait(rich_client)["lines"]
    turns = {d["turn"]: d for d in line["days"]}
    if rule == "count":
        assert set(turns) == {"year"}
        return
    day = turns["bought_back"]
    assert (day["day"], day["days"], day["last"]) == ("2026-11-29", 5, "2026-11-28")
    assert line["at_risk"] == pytest.approx(20_000)
    assert day["worth"] == pytest.approx(5_000)
    assert line["now_refused"] == pytest.approx(60_000)
    assert day["even"] == pytest.approx(600 - 5_000 / (100 * 0.75))
    # Against January: where the loss counts today, its saving is lost; where it does not, it is
    # carried on from there.
    year = turns["year"]
    ends = (-5_000, 0) if rule == "mark" else (0, 5_000)
    assert (year["worth"], year["worth_used"]) == (pytest.approx(ends[0]), pytest.approx(ends[1]))


def test_a_buy_typed_ahead_ends_its_days_later(rich_client: TestClient) -> None:
    """Bought again in three days, 7 days' caution: the loss is out of their reach 11 days on."""
    tax_settings(rich_client, tax_base="nominal", bought_back="mark")
    bank = account(rich_client, "Bank")
    _gain(rich_client, bank, 30_000)
    _hold(rich_client, bank, "DOWN", 80_000, 600)
    other = account(rich_client, "Other")
    add(rich_client, other, "2026-11-27", "buy", symbol="DOWN", units=100, amount=60_000)
    lines = {x["account_id"]: x for x in _wait(rich_client)["lines"]}
    (day,) = [d for d in lines[bank]["days"] if d["turn"] == "bought_back"]
    assert (day["day"], day["last"]) == ("2026-12-05", "2026-12-04")
    assert day["worth"] == pytest.approx(5_000)


def test_a_typed_inflation_raises_a_shekel_cost(rich_client: TestClient) -> None:
    """3% a year for the 38 days until January: the gain is over a cost raised by them; a holding in
    dollars does not move."""
    bank = account(rich_client, "Bank")
    _hold(rich_client, bank, "UP", 60_000, 1_000)
    usd = {"currency": "USD"}
    add(rich_client, bank, "2025-02-03", "deposit", amount=90_000, **usd)
    add(rich_client, bank, "2025-02-03", "buy", symbol="AAPL", units=900, price=10, **usd)
    tax_settings(rich_client, min_saving_ils=0)
    assert _wait(rich_client)["lines"] == []
    tax_settings(rich_client, wait_inflation_pct=3)
    (line,) = _wait(rich_client)["lines"]
    assert line["symbol"] == "UP"
    taxed = line["now"]["tax"] / 0.25
    cost = 100_000 - taxed  # at the index known today
    assert 60_000 < cost < 70_000
    later = line["days"][0]["later"]["tax"]
    assert later == pytest.approx(0.25 * (100_000 - cost * 1.03 ** (38 / 365)))


def test_how_long_a_wait(rich_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Counted to the last day before the change: 365 reach it from the first day of a leap year."""
    tax_settings(rich_client, tax_base="nominal", max_wait_days=36)
    bank = account(rich_client, "Bank")
    _gain(rich_client, bank, 30_000)
    _hold(rich_client, bank, "DOWN", 80_000, 600)
    assert _wait(rich_client)["lines"] == []
    tax_settings(rich_client, max_wait_days=37)
    assert len(_wait(rich_client)["lines"]) == 1
    _on(monkeypatch, "2028-01-01")
    tax_settings(rich_client, max_wait_days=365)
    add(rich_client, bank, "2028-01-01", "buy", symbol="WON2", units=1, amount=10)
    add(rich_client, bank, "2028-01-01", "sell", symbol="WON2", units=1, amount=30_010)
    (line,) = _wait(rich_client)["lines"]
    assert (line["days"][0]["day"], line["days"][0]["days"]) == ("2029-01-01", 366)


def test_its_past_is_its_own_bars(rich_client: TestClient) -> None:
    """A holding in the bars' currency has one; one in shekels with bars in dollars has none."""
    bank = account(rich_client, "Bank")
    _gain(rich_client, bank, 300_000)
    usd = {"currency": "USD"}
    add(rich_client, bank, "2025-02-03", "deposit", amount=90_000, **usd)
    add(rich_client, bank, "2025-02-03", "buy", symbol="AAPL", units=100, price=900, **usd)
    add(rich_client, bank, "2025-02-03", "buy", symbol="JPM", units=100, amount=900_000)
    by = {x["symbol"]: x["days"][0] for x in _wait(rich_client)["lines"]}
    past = by["AAPL"]["past"]
    assert 0 <= past["share"] <= 1
    assert past["periods"] > 200
    assert past["since"] < "2024"
    assert by["AAPL"]["last"] == "2026-12-30"  # New York, by the settlement too
    assert by["JPM"]["past"] is None


def test_what_is_left_out_or_refused(rich_client: TestClient) -> None:
    ids = write_ledger(rich_client)
    tax_settings(rich_client, min_saving_ils=0)
    got = _wait(rich_client)
    assert "TA35.TA" not in {x["symbol"] for x in got["lines"]}  # the exempt account's
    assert any(w.startswith("No price, not in the list: LOST") for w in got["warnings"])
    exempt = _wait(rich_client, holding={"account_id": ids["Study fund"], "symbol": "TA35.TA"})
    assert exempt["lines"] == []
    aapl = {"account_id": ids["Bank"], "symbol": "AAPL"}
    for body, status in [
        ({"holding": {**aapl, "symbol": "NONE"}}, 404),
        ({"holding": aapl, "units": 1e6}, 422),
        ({"holding": {"account_id": ids["Study fund"], "symbol": "TA35.TA"}, "units": 1e6}, 422),
        ({"units": 5}, 422),
    ]:
        assert rich_client.post("/api/ledger/wait", json=body).status_code == status
