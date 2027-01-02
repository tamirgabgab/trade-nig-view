"""WV8 (ADR 0273): where a number of the real portfolio comes from. The numbers are as they were
before it, and every explanation, computed again from the inputs it shows, is its number."""

from __future__ import annotations

import json
from datetime import date
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.api import ledger_explain
from app.api.ledger_overview import LedgerHeadline, LedgerHoldingNow
from app.storage.ledger import LedgerStore
from tests.api.rich_ledger import account, add, ok, rich_client, tax_settings, write_ledger
from tests.conftest import FIXTURES_DIR

__all__ = ["rich_client"]

BEFORE = json.loads((FIXTURES_DIR / "wv8_ledger_before.json").read_text(encoding="utf-8"))


def same(got: Any, want: Any, at: str = "") -> None:
    """Equal, and a float to 1e-12 (another machine's sums differ in the last bits)."""
    if isinstance(want, dict):
        want = cast("dict[str, Any]", want)
        assert got.keys() == want.keys(), at
        for k, v in want.items():
            same(got[k], v, f"{at}.{k}")
    elif isinstance(want, list):
        want = cast("list[Any]", want)
        assert len(got) == len(want), at
        for i, v in enumerate(want):
            same(got[i], v, f"{at}[{i}]")
    elif isinstance(want, float):
        assert got == pytest.approx(want, rel=1e-12, abs=1e-9), at
    else:
        assert got == want, at


def face(client: TestClient) -> Any:
    """The overview without what is said of its numbers: words, later than the recording (DP1)."""
    got = ok(client, "overview")
    for headline in (got["total"], *got["accounts"].values()):
        headline.pop("warnings")
    return got


def test_no_number_moved(rich_client: TestClient) -> None:
    ids = write_ledger(rich_client)
    same(face(rich_client), BEFORE["overview"])
    same(ok(rich_client, "if-sold"), BEFORE["if_sold"])
    tax_settings(rich_client, incomes_ils={2026: 600_000})
    same(ok(rich_client, "if-sold"), BEFORE["if_sold_surtax"])
    add(rich_client, ids["Bank"], "2026-12-10", "buy", symbol="TEVA.TA", units=100, price=31)
    same(face(rich_client), BEFORE["ahead"])


# Every number, computed again


def again(f: Any) -> float:
    """The number a fact's parts make, by hand and not by the app's own arithmetic."""
    v = [p["value"] for p in f["parts"]]
    out = v[0]
    for x in v[1:]:
        match f["how"]:
            case "sum":
                out += x
            case "difference":
                out -= x
            case "product":
                out *= x
            case "quotient" | "percent":
                out /= x
            case _:
                out = ((1 + out / 100) * (1 + x / 100) - 1) * 100
    return out * 100 if f["how"] == "percent" else out


def check(f: Any, at: str) -> None:
    """A computed fact is what its parts make; a rule says what it does; a source says where it is
    from."""
    here = f"{at} > {f['label']}"
    assert f["label"], here
    if "how" not in f:
        assert f.get("source") or f.get("provider"), here
        assert "parts" not in f, here
    elif f["how"] == "rule":
        assert f["rule"], here
        assert f.get("source") or f.get("parts"), here
    else:
        assert f["value"] == pytest.approx(again(f), rel=1e-9, abs=1e-7), here
    for part in f.get("parts", []):
        check(part, here)


def explained(client: TestClient, want: float | None, number: str, **of: Any) -> Any:
    """``number``'s explanation, which is ``want`` to the last digits (None: there is none)."""
    got = client.get("/api/ledger/explain", params={"number": number, **of})
    at = f"{number} {of}"
    if want is None:
        assert got.status_code == 404, at
        return None
    assert got.status_code == 200, f"{at}: {got.text}"
    fact = got.json()
    assert fact["value"] == pytest.approx(want, rel=1e-9, abs=1e-6), at
    check(fact, at)
    return fact


def share(change: Any) -> float | None:
    if change is None or change["base"] == 0:
        return None
    return 100 * change["amount"] / change["base"]


@pytest.fixture
def one_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each test asks for a hundred numbers of one ledger: it is read once for them all, and again
    after a write."""
    for name in ("Face", "Desk"):
        real, kept = getattr(ledger_explain, name), {}

        def reading(
            store: LedgerStore, *rest: Any, real: Any = real, kept: Any = kept, **more: Any
        ) -> Any:
            key = (len(store.transactions()), *more.values())
            if key not in kept:
                kept[key] = real(store, *rest, **more)
            return kept[key]

        monkeypatch.setattr(ledger_explain, name, reading)


def every_number(client: TestClient) -> int:
    """Checks each number of the overview, the holdings and the sale of them all; how many had an
    explanation."""
    over, sold = ok(client, "overview"), ok(client, "if-sold")
    held = {(h["account_id"], h["symbol"]): h for h in ok(client, "holdings")["holdings"]}
    tax = {(h["account_id"], h["symbol"]): h["tax"] for h in sold["holdings"]}
    found: list[Any] = []
    for account_id, head in [(None, over["total"]), *over["accounts"].items()]:
        of = {} if account_id is None else {"account_id": account_id}
        rest = {k: v for k, v in head.items() if k in HEADLINE}
        none = head["start"] is None
        numbers = rest | {"day": head["day"]["amount"], "day_pct": share(head["day"])}
        numbers["profit"] = None if none else head["profit"]
        found += [explained(client, want, k, **of) for k, want in numbers.items()]
    for r in over["holdings"]:
        key = (r["account_id"], r["symbol"])
        numbers = {k: r[k] for k in HOLDING}
        numbers |= {k: held[key][k] for k in ("units", "average_cost", "cost", "cost_ils")}
        numbers |= {"day": r["day"] and r["day"]["amount"], "day_pct": share(r["day"])}
        numbers["tax"] = tax.get(key)
        of = {"account_id": key[0], "symbol": key[1]}
        found += [explained(client, want, k, **of) for k, want in numbers.items()]
    found += [explained(client, sold[k], k) for k in ("tax", "fees", "after_tax")]
    for y in ok(client, "income", fetch=False)["years"]:
        due = y["left_to_pay"] + y["tax_paid"] + y["advance_paid"]
        found.append(explained(client, due, "year_tax", year=y["year"]))
        page = ok(client, "tax-year", year=y["year"])
        found.append(explained(client, page["own"]["tax"], "year_own", year=y["year"]))
        for b in page["banks"]:
            of = {"year": y["year"], "account_id": b["account_id"]}
            found.append(explained(client, b["tax"], "year_tax", **of))
            explained(client, None, "year_gains", **of)
        numbers = {"gains": y["gains"], "losses": -y["losses"], "dividends": y["dividends"]}
        found += [
            explained(client, want or None, f"year_{k}", year=y["year"])
            for k, want in numbers.items()
        ]
    return sum(f is not None for f in found)


HEADLINE = ("value", "twr_pct", "gain", "gain_pct")
HOLDING = ("price", "value", "weight_pct", "gain", "gain_pct")


def test_every_number_the_overview_has_is_asked_for() -> None:
    """A number added to the overview needs its explanation, or a reason here."""
    # Dates, names and words.
    in_titles = {"start", "closes_from", "closes_to", "still", "no_gain", "warnings"}
    assert set(LedgerHeadline.model_fields) - in_titles == {*HEADLINE, "day", "profit"}
    names = {"account_id", "symbol", "currency"}
    assert set(LedgerHoldingNow.model_fields) - names == {*HOLDING, "day"}


@pytest.mark.usefixtures("one_reading")
@pytest.mark.parametrize(
    "tax",
    [
        {},
        {"tax_base": "nominal", "incomes_ils": {2026: 600_000}},
        {"bought_back": "exclude", "bought_back_days": 60, "incomes_ils": {2026: 900_000}},
        {"bought_back": "mark", "bought_back_days": 60},
    ],
)
def test_every_explanation_makes_its_number(rich_client: TestClient, tax: dict[str, Any]) -> None:
    ids = write_ledger(rich_client)
    # Bought back near a sale at a loss, and a day typed ahead of today.
    add(rich_client, ids["Bank"], "2026-10-20", "sell", symbol="TEVA.TA", units=300, price=28)
    add(rich_client, ids["Bank"], "2026-11-02", "buy", symbol="TEVA.TA", units=150, price=29)
    tax_settings(rich_client, **tax)
    assert every_number(rich_client) > 140
    add(rich_client, ids["Bank"], "2026-12-10", "buy", symbol="TEVA.TA", units=100, price=31)
    every_number(rich_client)


@pytest.mark.usefixtures("one_reading")
@pytest.mark.parametrize(
    "losses",
    [
        {},
        {"set_off": False},
        {"carry": False, "foreign_first": True},
        {"dividends": False},
        {"funds": True, "pro_rata_credit": False},
    ],
)
def test_the_tax_under_each_loss_rule_makes_its_number(
    rich_client: TestClient, losses: dict[str, bool]
) -> None:
    """A year with dividends, and a sale at a loss larger than its gains."""
    bank = write_ledger(rich_client)["Bank"]
    more: dict[str, Any] = {"symbol": "AAPL", "amount": 900, "currency": "USD"}
    add(rich_client, bank, "2026-03-10", "dividend", **more)
    add(rich_client, bank, "2026-10-20", "sell", symbol="TEVA.TA", units=900, price=11)
    tax_settings(rich_client, losses=losses)
    sold = ok(rich_client, "if-sold")
    for number in ("tax", "after_tax"):
        explained(rich_client, sold[number], number)
    for h in sold["holdings"]:
        of = {"account_id": h["account_id"], "symbol": h["symbol"]}
        explained(rich_client, h["tax"], "tax", **of)


def test_an_empty_portfolio_and_a_number_it_has_not(rich_client: TestClient) -> None:
    for number in ("value", "tax", "fees", "after_tax"):
        explained(rich_client, 0.0, number)
    explained(rich_client, None, "twr_pct")
    explained(rich_client, None, "value", account_id=99)
    explained(rich_client, None, "price", symbol="AAPL")
    explained(rich_client, None, "price", account_id=99, symbol="AAPL")
    explained(rich_client, 0.0, "year_tax", year=2026)
    explained(rich_client, None, "year_tax")
    explained(rich_client, None, "value", year=2026)
    assert rich_client.get("/api/ledger/explain", params={"number": "odds"}).status_code == 422


def test_a_transaction_typed_ahead_leads_to_the_holdings_and_not_to_a_day_with_no_page(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ledger_explain, "israel_today", lambda: date(2026, 11, 20))
    bank = write_ledger(rich_client)["Bank"]
    add(rich_client, bank, "2026-12-10", "buy", symbol="TEVA.TA", units=100, price=31)
    of = {"number": "units", "account_id": bank, "symbol": "TEVA.TA"}
    links = {f["day"]: f["link"] for f in facts_of(ok(rich_client, "explain", **of)) if "link" in f}
    assert links.pop("2026-12-10") == {"to": "portfolio", "id": "holdings"}
    assert links
    assert all(link == {"to": "day", "id": day} for day, link in links.items())


def facts_of(f: Any) -> list[Any]:
    return [f, *(g for part in f.get("parts", []) for g in facts_of(part))]


def test_a_sale_today_is_shown_as_one_and_not_as_a_row_of_the_ledger(
    rich_client: TestClient,
) -> None:
    bank = write_ledger(rich_client)["Bank"]
    add(rich_client, bank, "2026-10-20", "sell", symbol="TEVA.TA", units=300, price=28)
    facts = facts_of(explained(rich_client, ok(rich_client, "if-sold")["tax"], "tax"))
    typed = [f["day"] for f in facts if f["label"] == "Sold for, less the commission"]
    assert set(typed) == {"2026-10-20"}
    assert all(f.get("link") != {"to": "day", "id": "2026-11-24"} for f in facts)
    assert {"Units of this lot", "Close", "Its share of the sale's fee"} <= {
        f["label"] for f in facts
    }


@pytest.mark.parametrize("day", ["2026-11-24", "2026-11-25"])
def test_the_tax_with_no_loss_also_after_midnight_in_israel(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch, day: str
) -> None:
    """Both end on Israel's day; and gains alone, whose sum may differ from the year's in the last
    bit."""
    for module in ("ledger_allocation", "ledger_performance"):
        monkeypatch.setattr(f"app.api.{module}.israel_today", lambda: date.fromisoformat(day))
    bank = account(rich_client, "Bank")
    for i in range(12):
        lot: dict[str, Any] = {"units": 7 + i, "price": 10.1 + i / 7, "currency": "USD"}
        add(rich_client, bank, f"2023-{i + 1:02}-03", "buy", symbol="AAPL", **lot)
        sold = ok(rich_client, "if-sold")
        assert sold["tax"] > 0
        for number in ("tax", "fees", "after_tax"):
            explained(rich_client, sold[number], number)


def test_a_holding_bought_after_the_last_close_has_no_change_yet(rich_client: TestClient) -> None:
    bank = account(rich_client, "Bank")
    lot: dict[str, Any] = {"units": 5, "price": 20, "currency": "USD"}
    add(rich_client, bank, "2026-11-24", "buy", symbol="AAPL", **lot)
    fact = explained(rich_client, 0.0, "day", account_id=bank, symbol="AAPL")
    assert fact["source"] == "Your ledger: not held yet at the last close"
    every_number(rich_client)


def test_a_holding_worth_nothing_still_has_its_units_and_cost(rich_client: TestClient) -> None:
    bank = account(rich_client, "Bank")
    add(rich_client, bank, "2026-11-02", "opening_lot", symbol="FREE", units=10, amount=0)
    of = {"account_id": bank, "symbol": "FREE"}
    for number, want in {"units": 10.0, "cost": 0.0, "average_cost": 0.0}.items():
        explained(rich_client, want, number, **of)
    explained(rich_client, None, "value", **of)
    explained(rich_client, None, "day", **of)


def test_a_funds_deposit_alone_pays_the_deposit_fee(rich_client: TestClient) -> None:
    pension = write_ledger(rich_client)["Pension"]
    add(rich_client, pension, "2026-09-10", "interest", amount=100)
    want = ok(rich_client, "overview")["accounts"][str(pension)]["value"]
    parts = explained(rich_client, want, "value", account_id=pension)["parts"]
    assert {(p["label"], p["value"]) for p in parts[1:3]} == {
        ("Deposit, less its fee", 1970.0),
        ("Interest", 100.0),
    }
