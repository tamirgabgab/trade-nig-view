"""``/api/ledger/net-worth`` (DH4, ADR 0294), on the synthetic E2E prices and the Bank of Israel's
snapshots."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import REPO_ROOT
from app.errors import DataUnavailableError
from app.macro.service import MacroService

DAY = date(2026, 11, 20)
MACRO = REPO_ROOT / "frontend" / "e2e" / "data" / "macro"
CAR: dict[str, Any] = {
    "name": "Car",
    "kind": "vehicle",
    "values": [{"day": "2026-01-10", "amount": 80_000}],
}
LOAN: dict[str, Any] = {
    "name": "Loan",
    "day": "2025-11-01",
    "amount": 100_000,
    "months": 60,
    "rate_pct": 6,
}
#: A flat apartment with one fixed track, bought on 1 January.
HOME: dict[str, Any] = {
    "start": "2026-01-01",
    "end": "2030-01-01",
    "price": 1_000_000,
    "equity": 400_000,
    "tracks": [{"months": 240, "rate_pct": 4.8}],
    "value": {"mode": "assumed", "mean_pct": 0},
    "sale": {"early_repayment_pct": 1},
}


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    for name in ("ledger_worth", "ledger_performance"):
        monkeypatch.setattr(f"app.api.{name}.israel_today", lambda: DAY)
    return e2e_client


def send(client: TestClient, path: str, body: dict[str, Any], status: int = 204) -> str:
    got = client.post(f"/api/ledger/{path}", json=body)
    assert got.status_code == status, got.text
    return got.text


def read(client: TestClient, **body: Any) -> dict[str, Any]:
    got = client.post("/api/ledger/net-worth", json=body)
    assert got.status_code == 200, got.text
    return got.json()


def cash(client: TestClient, day: str = "2026-06-01", amount: float = 5000) -> None:
    account = {"name": "Cash", "currency": "ILS", "kind": "cash"}
    made = client.post("/api/ledger/accounts", json=account).json()["id"]
    row = {"account_id": made, "currency": "ILS", "kind": "deposit", "day": day, "amount": amount}
    assert client.post("/api/ledger/transactions", json=row).status_code == 201


def parts(got: dict[str, Any]) -> dict[str, list[float]]:
    rows: list[dict[str, Any]] = got["parts"]
    return {p["group"]: p["values"] for p in rows}


def published(series: str) -> dict[str, float]:
    rows = (row.split(",") for row in (MACRO / f"{series}.csv").read_text().split()[1:])
    return {day: float(value) for day, value in rows}


def at(got: dict[str, Any], group: str, day: str) -> float:
    days: list[str] = got["days"]
    return parts(got)[group][days.index(day)]


def test_nothing_typed_is_the_accounts_alone(client: TestClient) -> None:
    empty = read(client)
    assert (empty["days"], empty["parts"]) == (["2026-11-20"], [])
    cash(client)
    got = read(client)
    assert (got["days"][0], got["days"][-1]) == ("2026-06-01", "2026-11-20")
    assert parts(got) == {"portfolio": [5000.0] * len(got["days"])}
    same = client.get("/api/ledger/performance", params={"benchmark": ""}).json()
    assert (got["days"], parts(got)["portfolio"]) == (same["days"], same["value"])


def test_assets_by_kind_from_their_first_value_with_their_pace(client: TestClient) -> None:
    cash(client, "2026-01-01")
    send(client, "assets", CAR | {"pace_pct": -12})
    bikes = [{"day": "2026-03-01", "amount": 1000}, {"day": "2026-02-01", "amount": 2000}]
    send(client, "assets", CAR | {"name": "Bike", "values": bikes})
    got = read(client)
    assert at(got, "vehicle", "2026-01-09") == 0
    assert at(got, "vehicle", "2026-01-10") == 80_000
    then = 80_000 * 0.88 ** (22 / 365.25)
    assert at(got, "vehicle", "2026-02-01") == pytest.approx(then + 2000, rel=1e-12)
    bike, car = got["assets"]
    assert (bike["name"], bike["now"], bike["values"][0]["day"]) == ("Bike", 1000, "2026-02-01")
    assert car["pace_pct"] == -12
    assert car["now"] + 1000 == pytest.approx(parts(got)["vehicle"][-1])


def test_a_dollar_asset_follows_the_banks_rate(client: TestClient) -> None:
    gold: dict[str, Any] = {"name": "Gold", "kind": "valuables", "currency": "USD"}
    send(client, "assets", gold | {"values": [{"day": "2026-11-01", "amount": 100}]})
    got = read(client)
    assert got["days"][0] == "2026-11-01"  # no account: from the first asset
    (row,) = got["assets"]
    assert row["now_own"] == 100
    assert 200 < row["now"] < 500
    assert parts(got)["valuables"][-1] == row["now"]


def test_a_loans_schedule_its_next_payment_and_the_banks_balance(client: TestClient) -> None:
    send(client, "loans", LOAN)
    (loan,) = read(client)["loans"]
    # By hand: 100,000 at 0.5% a month, 1,933.28 a month, 12 payments by 1 November 2026.
    payment = 100_000 * 0.005 / (1 - 1.005**-60)
    owed = 100_000 * 1.005**12 - payment * (1.005**12 - 1) / 0.005
    assert loan["now"] == pytest.approx(owed, rel=1e-9)
    assert loan["payment"] == pytest.approx(payment, rel=1e-9)
    assert (loan["ends"], loan["rate_now_pct"]) == ("2030-11-01", pytest.approx(6))

    balances = [{"day": "2026-10-15", "amount": 50_000}]
    changed = client.put(f"/api/ledger/loans/{loan['id']}", json=LOAN | {"balances": balances})
    assert changed.status_code == 204, changed.text
    got = read(client)
    assert at(got, "loans", "2026-10-15") == -50_000
    # On 1 November a payment of the new balance over the 49 months left.
    left = 50_000 * 1.005 - 50_000 * 0.005 / (1 - 1.005**-49)
    assert got["loans"][0]["now"] == pytest.approx(left, rel=1e-9)
    assert got["loans"][0]["payment"] == pytest.approx(payment * left / owed, rel=1e-9)
    assert parts(got)["loans"][-1] == pytest.approx(-left, rel=1e-9)


def test_a_prime_and_a_linked_loan_follow_the_published_series(client: TestClient) -> None:
    send(client, "loans", LOAN | {"rate_kind": "prime", "rate_pct": -0.5})
    send(client, "loans", LOAN | {"name": "Linked", "linked": True})
    linked, prime = read(client)["loans"]
    # The rate of 1 November's payment, and the index's level on each payment's day.
    rates, index = published("boi_rate"), published("cpi")
    known = rates[max(d for d in rates if d <= "2026-11-01")]
    assert prime["rate_now_pct"] == pytest.approx(known + 1.5 - 0.5)
    months = ["2025-11-01", "2025-12-01", *(f"2026-{m:02}-01" for m in range(1, 12))]
    level = [index[max(d for d in index if d <= m)] for m in months]
    owed = 100_000.0
    for k in range(12):
        owed *= level[k + 1] / level[k]
        owed = owed * 1.005 - owed * 0.005 / (1 - 1.005 ** (k - 60))
    assert linked["now"] == pytest.approx(owed, rel=1e-9)


def test_a_loan_over_has_no_payment_and_a_repaid_one_owes_nothing(client: TestClient) -> None:
    send(client, "loans", LOAN | {"months": 6})
    send(client, "loans", LOAN | {"balances": [{"day": "2026-03-03", "amount": 0}]})
    got = read(client)
    assert [(n["now"], n["payment"]) for n in got["loans"]] == [(0, None), (0, None)]
    assert parts(got)["loans"][0] == -200_000


def test_the_parts_are_what_is_owned_then_what_is_owed(client: TestClient) -> None:
    cash(client, "2025-12-01")
    send(client, "loans", LOAN)
    send(client, "assets", CAR)
    send(client, "assets", CAR | {"name": "A flat", "kind": "real_estate"})
    groups = [p["group"] for p in read(client, apartment="Mine", home=HOME)["parts"]]
    assert groups == ["portfolio", "apartment", "real_estate", "vehicle", "mortgage", "loans"]


def test_the_apartment_and_the_banks_balance_of_its_mortgage(client: TestClient) -> None:
    cash(client, "2025-12-01")
    got = read(client, apartment="Mine", home=HOME)
    computed = got["apartment"]["computed"]
    assert at(got, "mortgage", "2025-12-31") == 0
    assert at(got, "apartment", "2026-01-01") == 1_000_000
    assert at(got, "mortgage", "2026-01-01") == -600_000
    assert got["apartment"]["balance"] == computed == -parts(got)["mortgage"][-1]
    planner = client.post("/api/planner/home", json=HOME).json()
    point = [p for p in planner["path"] if p["date"] <= "2026-11-20"][-1]
    assert got["apartment"]["after_sale"] == pytest.approx(point["net_worth"])

    mine = {"apartment": "Mine", "day": "2026-01-01", "amount": 600_000}
    assert (got["apartment"]["bought"], got["apartment"]["loan"]) == (mine["day"], mine["amount"])
    typed = mine | {"balances": [{"day": "2026-11-10", "amount": 500_000}]}
    assert client.put("/api/ledger/mortgage", json=typed).status_code == 204
    after = read(client, apartment="Mine", home=HOME)
    assert (after["apartment"]["balance"], after["apartment"]["computed"]) == (500_000, computed)
    # Less to repay, and 1% less of the fee for doing it early.
    more = after["apartment"]["after_sale"] - got["apartment"]["after_sale"]
    assert more == pytest.approx((computed - 500_000) * 1.01)
    assert after["mortgage"] == typed["balances"]
    # It is that apartment's alone.
    assert read(client, apartment="Other", home=HOME)["apartment"]["balance"] == computed
    early = mine | {"balances": [{"day": "2025-12-31", "amount": 1}]}
    refused = client.put("/api/ledger/mortgage", json=early)
    assert (refused.status_code, "before the loan" in refused.text) == (422, True)
    none = client.put("/api/ledger/mortgage", json=typed | {"balances": []})
    assert none.status_code == 204
    assert read(client, apartment="Mine", home=HOME)["mortgage"] == []


REFUSED: list[tuple[str, dict[str, Any], str]] = [
    ("assets", CAR | {"values": []}, "at least 1"),
    ("assets", CAR | {"name": "  "}, "Name it"),
    ("assets", CAR | {"values": [{"day": "2026-11-21", "amount": 1}]}, "not come yet"),
    ("assets", CAR | {"values": CAR["values"] * 2}, "one day"),
    ("assets", CAR | {"pace_pct": -100}, "greater than -100"),
    ("loans", LOAN | {"day": "2026-11-21"}, "not come yet"),
    ("loans", LOAN | {"balances": [{"day": "2025-10-31", "amount": 1}]}, "before the loan"),
    ("loans", LOAN | {"day": "1990-01-01", "rate_kind": "prime"}, "starts on"),
]


def test_the_banks_balances_are_of_one_mortgage_and_not_of_whatever_takes_its_choice(
    client: TestClient,
) -> None:
    """The Apartment tab is one choice whatever it holds, and a scenario may be saved over."""
    typed = {"apartment": "home:", "day": "2026-01-01", "amount": 600_000}
    typed |= {"balances": [{"day": "2026-11-10", "amount": 500_000}]}
    assert client.put("/api/ledger/mortgage", json=typed).status_code == 204
    another = read(client, apartment="home:", home=HOME | {"price": 1_300_000})
    assert another["apartment"]["balance"] == another["apartment"]["computed"] > 850_000
    assert another["mortgage"] == []
    assert any("another mortgage" in w for w in another["warnings"])
    back = read(client, apartment="home:", home=HOME)
    assert (back["apartment"]["balance"], back["warnings"]) == (500_000, [])


def test_a_transaction_typed_ahead_does_not_move_the_rest_ahead(client: TestClient) -> None:
    cash(client, "2025-12-01")
    send(client, "assets", CAR | {"pace_pct": -12})
    send(client, "loans", LOAN)
    now = read(client, apartment="Mine", home=HOME)
    row = {"account_id": 1, "currency": "ILS", "kind": "deposit", "day": "2027-02-20"}
    assert client.post("/api/ledger/transactions", json=row | {"amount": 7}).status_code == 201
    ahead = read(client, apartment="Mine", home=HOME)
    assert ahead["days"][-1] == "2027-02-20"
    for part in ("assets", "loans", "apartment"):
        assert ahead[part] == now[part]
    last = {g: v[-1] for g, v in parts(now).items()}
    assert {g: v[-1] for g, v in parts(ahead).items()} == last | {"portfolio": 5007.0}


def test_a_dollar_asset_with_no_rate_is_said_and_the_rest_is_there(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    cash(client)
    gold = {"name": "Gold", "currency": "USD", "kind": "valuables"}
    send(client, "assets", CAR | gold)
    send(client, "assets", CAR)

    def no_rate(_: object) -> None:
        raise DataUnavailableError("nothing kept")

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", no_rate)
    got = read(client)
    assert [(a["name"], a["now"]) for a in got["assets"]] == [("Car", 80_000), ("Gold", None)]
    assert set(parts(got)) == {"portfolio", "vehicle"}
    assert "Gold is not counted: no Bank of Israel dollar rate" in got["warnings"]


@pytest.mark.parametrize(("path", "body", "says"), REFUSED)
def test_what_cannot_be_right_is_refused(
    client: TestClient, path: str, body: dict[str, Any], says: str
) -> None:
    assert says in send(client, path, body, 422)
    assert read(client)["parts"] == []


def test_a_loan_with_no_rate_to_read_is_said_and_not_counted(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    send(client, "loans", LOAN | {"rate_kind": "prime", "rate_pct": 0})
    send(client, "loans", LOAN | {"name": "Fixed"})
    whole = MacroService.get

    def get(self: MacroService, series: str) -> Any:
        if series == "boi_rate":
            raise DataUnavailableError("no rate today")
        return whole(self, series)

    monkeypatch.setattr(MacroService, "get", get)
    got = read(client)
    assert got["warnings"] == ["The loan Loan is not counted: no rate today"]
    assert [n["now"] is None for n in got["loans"]] == [False, True]
    assert parts(got)["loans"][-1] == -got["loans"][0]["now"]


def test_one_that_is_deleted_is_not_there(client: TestClient) -> None:
    send(client, "assets", CAR)
    send(client, "loans", LOAN)
    got = read(client)
    for path, row in (("assets", got["assets"][0]), ("loans", got["loans"][0])):
        assert client.delete(f"/api/ledger/{path}/{row['id']}").status_code == 204
        assert client.delete(f"/api/ledger/{path}/{row['id']}").status_code == 404
    assert client.put("/api/ledger/assets/0", json=CAR).status_code == 404
    assert read(client)["parts"] == []
