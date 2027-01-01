"""``/api/ledger/employer`` and ``/awards`` (RM10, ADR 0244), on the synthetic E2E prices: AAPL
since 2001, SPY since 2021 and the dollar's rate since 2015."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_macro_service
from app.data.corporate_actions import Event
from app.errors import DataUnavailableError

DAY = date(2026, 11, 20)
RSU = {"kind": "rsu", "symbol": "AAPL", "day": "2023-05-15", "units": 160}
ESPP = {"kind": "espp", "symbol": "AAPL", "day": "2026-05-29", "units": 20, "price": 50}


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    for name in ("ledger_allocation", "ledger_employer"):
        monkeypatch.setattr(f"app.api.{name}.israel_today", lambda: DAY)
    return e2e_client


def portfolio(client: TestClient) -> None:
    """A dollar account with SPY and AAPL and dollars left."""
    got = client.post(
        "/api/ledger/accounts", json={"name": "Broker", "currency": "USD", "kind": "brokerage"}
    )
    body = {"account_id": got.json()["id"], "day": "2025-01-06", "currency": "USD"}
    for fields in (
        {"kind": "deposit", "amount": 5000},
        {"kind": "buy", "symbol": "SPY", "units": 10, "price": 100},
        {"kind": "buy", "symbol": "AAPL", "units": 10, "price": 100},
    ):
        got = client.post("/api/ledger/transactions", json=body | fields)
        assert got.status_code == 201, got.text


def award(client: TestClient, *awards: dict[str, Any], status: int = 204) -> str:
    got = client.post("/api/ledger/awards", json=[*awards])
    assert got.status_code == status, got.text
    return got.text


def read(client: TestClient) -> dict[str, Any]:
    got = client.get("/api/ledger/employer")
    assert got.status_code == 200, got.text
    return got.json()


def setting(client: TestClient, section: str, **values: Any) -> None:
    doc = client.get("/api/settings").json()
    doc["settings"][section] |= values
    got = client.put(
        "/api/settings", json={"revision": doc["revision"], "settings": doc["settings"]}
    )
    assert got.status_code == 200, got.text


def test_none(client: TestClient) -> None:
    got = read(client)
    assert (got["awards"], got["exposure"], got["value"], got["tax"]) == ([], [], 0, 0)


def test_the_awards_their_tax_and_the_exposure(client: TestClient) -> None:
    portfolio(client)
    award(client, RSU | {"sold": 10}, ESPP)
    got = read(client)
    grant, bought = got["awards"]
    # 16 tranches of 10; the first four on the cliff, 14 by 15 November 2026.
    assert (grant["held"], grant["unvested"]) == (130, 20)
    assert grant["capital_from"] == "2025-05-15"
    assert grant["next_vest"] == {"day": "2027-02-15", "units": 10}
    assert (bought["held"], bought["unvested"], bought["next_vest"]) == (20, 0, None)
    assert bought["capital_from"] == "2028-05-29"
    price = grant["value"] / 130
    assert bought["value"] == pytest.approx(20 * price)
    assert got["value"] == pytest.approx(150 * price)
    assert got["unvested_value"] == pytest.approx(20 * price)
    assert not got["income_known"]
    assert got["tax"] == pytest.approx(0.47 * got["work"] + 0.25 * max(got["capital"], 0))
    assert got["after_tax"] == pytest.approx(got["value"] - got["tax"])
    sold = client.get("/api/ledger/if-sold").json()
    rows = {(r["kind"], r["name"]): r["cells"] for r in got["exposure"]}
    alone, vested, everything = (c["share"] for c in rows[("employer", "AAPL")])
    aapl = 10 * price
    assert alone == pytest.approx(aapl / sold["value"])
    assert vested == pytest.approx((aapl + 150 * price) / (sold["value"] + 150 * price))
    assert everything == pytest.approx((aapl + 170 * price) / (sold["value"] + 170 * price))
    assert set(rows) == {
        ("employer", "AAPL"),
        ("sector", "Information Technology"),
        ("currency", "USD"),
        ("largest", None),
        ("top5", None),
    }


def test_a_yearly_income_brings_the_brackets_and_the_joint_surtax(client: TestClient) -> None:
    portfolio(client)
    award(client, RSU, ESPP)
    top = read(client)["tax"]
    setting(client, "portfolio", incomes_ils={2026: 120_000})
    low = read(client)
    assert low["income_known"]
    assert 0 < low["tax"] < top
    setting(client, "portfolio", incomes_ils={2026: 2_000_000})
    assert read(client)["tax"] > top  # the surtax


def test_the_ledger_and_what_claude_reads_stay_without_them(client: TestClient) -> None:
    portfolio(client)
    paths = ("allocation", "if-sold", "holdings", "risk", "guard", "stress")
    before = [client.get(f"/api/ledger/{p}").json() for p in paths]
    award(client, RSU)
    assert [client.get(f"/api/ledger/{p}").json() for p in paths] == before


def test_stress_with_them(client: TestClient) -> None:
    portfolio(client)
    award(client, RSU)
    alone, both = (
        client.get("/api/ledger/stress", params={"spy_pct": -20, "employer": e}).json()
        for e in (False, True)
    )
    value = read(client)["value"]
    assert both["total"] == pytest.approx(alone["total"] + value)
    assert both["shock"]["covered"] == pytest.approx(alone["shock"]["covered"] + value)
    aapl = [next(h for h in x["holdings"] if h["symbol"] == "AAPL") for x in (alone, both)]
    assert aapl[1]["value"] == pytest.approx(aapl[0]["value"] + value)


def test_a_correction_and_a_deletion(client: TestClient) -> None:
    award(client, RSU, ESPP)
    first, second = read(client)["awards"]
    url = f"/api/ledger/awards/{first['id']}"
    assert client.put(url, json=RSU | {"units": 80, "sold": 5}).status_code == 204
    assert client.delete(f"/api/ledger/awards/{second['id']}").status_code == 204
    (left,) = read(client)["awards"]
    assert (left["id"], left["units"], left["sold"]) == (first["id"], 80, 5)
    assert client.delete(f"/api/ledger/awards/{second['id']}").status_code == 404
    assert client.put(f"/api/ledger/awards/{second['id']}", json=ESPP).status_code == 404


@pytest.mark.parametrize(
    ("bad", "said"),
    [
        ({"symbol": "NOPE1"}, "is not a symbol of ChartLab"),
        ({"day": "2026-11-21"}, "has not come yet"),
        ({"sold": 141}, "only 140 have vested"),
        ({"kind": "espp", "price": 0}, "what a unit was bought for"),
    ],
)
def test_the_refusals_save_nothing(client: TestClient, bad: dict[str, Any], said: str) -> None:
    assert said in award(client, ESPP, RSU | bad, status=422)
    assert read(client)["awards"] == []


def test_filled_from_the_equity_tab(client: TestClient) -> None:
    form = {
        "salary": 20_000,
        "year": 2026,
        "rsu": {
            "symbol": "aapl",
            "start": "2024-02-01",
            "grant": 100_000,
            "grants": 5,
            "vest_every": 1,
        },
        "espp": {"symbol": "AAPL", "start": "2025-06-01"},
    }
    got = client.post("/api/ledger/awards/proposed", json=form)
    assert got.status_code == 200, got.text
    awards = got.json()["awards"]
    grants = [a for a in awards if a["kind"] == "rsu"]
    assert [a["day"] for a in grants] == ["2024-02-01", "2025-02-01", "2026-02-01"]
    assert all(a["units"] == round(a["units"]) > 0 and a["vest_every"] == 1 for a in grants)
    bought = [a for a in awards if a["kind"] == "espp"]
    assert len(bought) == 2
    assert all(a["price"] > 0 for a in bought)
    assert read(client)["awards"] == []  # nothing written
    award(client, *awards[:2])
    again = client.post("/api/ledger/awards/proposed", json=form).json()
    assert again["awards"] == awards[2:]
    assert "2 already here, left out" in again["warnings"]


def test_an_old_price_of_the_employers_is_said(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    portfolio(client)
    award(client, RSU)
    assert read(client)["warnings"] == []
    for name in ("ledger_allocation", "ledger_employer"):
        monkeypatch.setattr(f"app.api.{name}.israel_today", lambda: date(2026, 11, 28))
    # SPY's is as old, and is the portfolio's to say.
    assert read(client)["warnings"] == ["AAPL: price carried from 2026-11-20"]


def test_a_split_since_an_award_was_saved_is_warned_of(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no account in the ledger too. The units are the user's to correct (Yahoo lists
    some spin-offs as splits), and the warning stays until they say that they count it."""
    award(client, RSU, ESPP)
    after = date(2026, 11, 24)
    events = [Event("split", DAY, 3.0), Event("split", date(2026, 11, 23), 2.0)]
    answers: list[tuple[list[Event], date | None]] = [(events, DAY), ([], None)]

    def actions(*_: object) -> tuple[list[Event], date | None]:
        return answers[0]

    monkeypatch.setattr("app.data.bar_service.BarService.yahoo_actions", actions)

    def edit(position: int, **fields: Any) -> None:
        row = read(client)["awards"][position]
        body = {k: row[k] for k in ("kind", "symbol", "day", "units", "price", "sold")} | fields
        assert client.put(f"/api/ledger/awards/{row['id']}", json=body).status_code == 204

    def told(warnings: list[str] | None = None) -> list[str]:
        got = read(client)["warnings"] if warnings is None else warnings
        return [w[:18] for w in got if "a split of 2 for 1" in w]

    def health() -> list[Any]:
        issues = client.get("/api/ledger/health").json()["issues"]
        return [(i["kind"], i["symbol"], i["day"], i["ratio"]) for i in issues]

    for name in ("ledger_allocation", "ledger_employer"):
        monkeypatch.setattr(f"app.api.{name}.israel_today", lambda: after)
    edit(0, units=161)  # after the split, before the check read it
    assert (told(), health()) == ([], [])
    both = ["AAPL of 2023-05-15", "AAPL of 2026-05-29"]
    for messages in (1, 0):  # told once, and an empty answer forgets nothing
        assert client.post("/api/ledger/guard/check").json() == {"messages": messages}
        assert (told(), health()) == (both, [("award_split", "AAPL", "2026-11-23", 2.0)])
        answers.reverse()
    assert "a split of AAPL is not in your employer's shares" in client.get("/api/inbox").text
    splits = client.get("/api/ledger/splits").json()
    assert (told(splits["employer"]), splits["proposals"], splits["warnings"]) == (both, [], [])
    edit(0, sold=20)  # another field, or the units: nothing is said of the split
    edit(0, units=320, sold=40)
    assert told() == both
    edit(0, saved=after.isoformat())
    assert told() == both[1:]
    old = read(client)["awards"][1]
    client.delete(f"/api/ledger/awards/{old['id']}")
    back = {k: old[k] for k in ("kind", "symbol", "day", "units", "price", "saved")}
    award(client, back)  # the undo of a deletion
    assert told() == both[1:]
    answers.reverse()
    (failed,) = client.get("/api/ledger/splits").json()["warnings"]
    assert failed.startswith("AAPL: Yahoo gave no bars")
    edit(1, symbol="SPY")
    assert read(client)["awards"][1]["saved"] == DAY.isoformat()
    edit(1, saved=after.isoformat())
    assert (told(), health()) == ([], [])


def test_a_loss_of_the_portfolio_is_set_off_first(client: TestClient) -> None:
    """Units bought dear: selling all of it leaves a loss that the shares' capital gain uses."""
    portfolio(client)
    award(client, RSU | {"day": "2016-05-15"})
    alone = read(client)
    assert alone["capital"] > 0
    body = {"account_id": 1, "day": "2025-01-06", "currency": "USD", "kind": "buy"}
    dear = body | {"symbol": "AAPL", "units": 1, "price": 1_000_000}
    assert client.post("/api/ledger/transactions", json=dear).status_code == 201
    joint = read(client)
    assert joint["capital"] == alone["capital"]
    assert joint["tax"] == pytest.approx(0.47 * joint["work"])
    assert alone["tax"] > joint["tax"]


def test_the_cost_linked_to_the_cpi(client: TestClient) -> None:
    portfolio(client)
    award(client, RSU, ESPP)
    plain = read(client)
    setting(client, "equity", linkage="cpi")
    linked = read(client)
    assert linked["value"] == plain["value"]
    assert linked["work"] != plain["work"]
    assert linked["warnings"] == plain["warnings"]
    app: FastAPI = client.app  # pyright: ignore[reportAssignmentType]

    class NoCpi:
        def get(self, series: str) -> Any:
            if series == "cpi":
                raise DataUnavailableError("no CPI")
            return app.state.macro_service.get(series)

    app.dependency_overrides[get_macro_service] = NoCpi
    try:
        assert any("No CPI" in w for w in read(client)["warnings"])
    finally:
        app.dependency_overrides.clear()


def test_a_purchase_without_a_trustee_is_not_linked(client: TestClient) -> None:
    """Also one from before the closes, which has no reference value; Goals takes the same."""
    portfolio(client)
    award(client, ESPP, ESPP | {"day": "1990-01-02", "price": 0.1})
    espp = client.get("/api/settings").json()["settings"]["equity"]["espp"]
    setting(client, "equity", espp=espp | {"track": "3i"})
    plain = read(client)
    setting(client, "equity", linkage="cpi")
    linked = read(client)
    assert plain["work"] > 0
    assert (linked["work"], linked["capital"]) == (plain["work"], plain["capital"])
    assert linked["warnings"] == plain["warnings"]
