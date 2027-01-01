"""RM2 (ADR 0222): ``POST /api/ledger/year-end`` against the simulator and against the same sales
written in the ledger, why a holding that is down saves nothing, and a loss bought back."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.ledger_allocation import israel_today
from app.errors import DataUnavailableError
from app.ledger.tax_dates import last_days
from app.ledger.year_end import days_left
from app.planner.data import FxSeries

NOW = datetime.now(UTC)
TODAY = israel_today()
OLD = "2025-03-03"


def _clock(monkeypatch: pytest.MonkeyPatch, utc: datetime) -> None:
    class Clock(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> datetime:
            return utc.astimezone(tz)

    monkeypatch.setattr("app.api.ledger_performance.datetime", Clock)


@pytest.fixture(autouse=True)
def _same_day(monkeypatch: pytest.MonkeyPatch) -> None:
    """The app's day is ``TODAY``, also when a long run passes Israel's midnight on its way here."""
    _clock(monkeypatch, NOW)


def _account(client: TestClient, kind: str = "brokerage", name: str = "A") -> int:
    made = client.post("/api/ledger/accounts", json={"name": name, "currency": "ILS", "kind": kind})
    assert made.status_code == 201, made.text
    return int(made.json()["id"])


def _add(client: TestClient, account: int, day: date | str, **body: object) -> None:
    row = {"account_id": account, "day": str(day), "currency": "ILS", **body}
    made = client.post("/api/ledger/transactions", json=row)
    assert made.status_code == 201, made.text


def _hold(
    client: TestClient, account: int, symbol: str, cost: float, price: float, **buy: object
) -> None:
    """100 units bought for ``cost`` in all, and worth ``price`` each today (typed)."""
    row = {"units": 100, "amount": cost, **buy}
    _add(client, account, OLD, kind="buy", symbol=symbol, **row)
    typed = client.put(
        f"/api/ledger/prices/{symbol}", json={"day": str(israel_today()), "price": price}
    )
    assert typed.status_code < 300, typed.text


def _settings(
    client: TestClient, losses: dict[str, bool] | None = None, **portfolio: object
) -> None:
    doc = client.get("/api/settings").json()
    doc["settings"]["portfolio"] |= portfolio
    doc["settings"]["planner"]["losses"] |= losses or {}
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200


STRICT = {"dividends": False, "carry": False}
LENIENT = {"foreign_first": False, "funds": True}


def _list(client: TestClient, *left_out: tuple[int, str]) -> Any:
    keys = [{"account_id": a, "symbol": s} for a, s in left_out]
    got = client.post("/api/ledger/year-end", json={"left_out": keys})
    assert got.status_code == 200, got.text
    return got.json()


def _sale(client: TestClient, account: int, symbol: str, units: float = 100) -> Any:
    ask = {"account_id": account, "symbol": symbol, "units": units}
    got = client.post("/api/ledger/sale", json=ask)
    assert got.status_code == 200, got.text
    return got.json()


def _years(client: TestClient) -> dict[int, Any]:
    got = client.get("/api/ledger/income", params={"fetch": False})
    assert got.status_code == 200, got.text
    return {y["year"]: y for y in got.json()["years"]}


def _why(got: Any) -> dict[str, str]:
    return {x["symbol"]: x["reason"] for x in got["nothing"]}


@pytest.fixture
def account(client: TestClient) -> int:
    """Nominal, a fee of 0.1%, and a gain of 20,000 already made this year: 5,000 of tax. LOSSA is
    down 12,000 and LOSSB 15,000; WIN is up."""
    _settings(client, tax_base="nominal")
    a = _account(client)
    _add(client, a, "2025-01-02", kind="deposit", amount=500_000)
    _add(client, a, OLD, kind="buy", symbol="DONE", units=100, amount=10_000)
    _add(client, a, TODAY, kind="sell", symbol="DONE", units=100, amount=30_000)
    _hold(client, a, "LOSSA", 20_000, 80)
    _hold(client, a, "LOSSB", 25_000, 100)
    _hold(client, a, "WIN", 1_000, 50)
    terms = {"fee_min": 0, "fee_pct": 0.1, "tax_exempt": None}
    assert client.put(f"/api/ledger/accounts/{a}/terms", json=terms).status_code == 204
    return a


def test_each_line_is_the_simulators_sale_of_all_of_it(client: TestClient, account: int) -> None:
    got = _list(client)
    assert [x["symbol"] for x in got["lines"]] == ["LOSSB", "LOSSA"]  # the largest saving first
    for line in got["lines"]:
        sale = _sale(client, account, line["symbol"])
        assert line["saving"] == pytest.approx(-sale["now"]["tax"])
        assert (line["fee"], line["value"]) == (sale["fee_ils"], sale["gross_ils"])
        assert line["loss"] == pytest.approx(-sum(x["taxable"] for x in sale["lots"]))
        assert (line["at_risk"], line["saving_without"]) == (0, pytest.approx(line["saving"]))
        assert line["lots"] is None
    b, a = got["lines"]
    assert (a["loss"], a["saving"]) == (12_008, pytest.approx(3002))  # the fee is in the loss
    assert (b["loss"], b["saving"]) == (15_010, pytest.approx(3752.5))
    assert got["nothing"] == []  # WIN is up: not in either
    assert (got["as_of"], got["year"]) == (str(TODAY), TODAY.year)
    assert got["days_left"] == days_left(TODAY)
    safe = last_days("new_york", TODAY.year).safe
    assert (got["safe_day"], got["late"]) == (str(safe), safe < TODAY)


@pytest.fixture
def last_days_of_2026(monkeypatch: pytest.MonkeyPatch) -> Callable[[int], None]:
    """Moves the app's day to one of December 2026, a Thursday the 31st."""
    return lambda day: _clock(monkeypatch, datetime(2026, 12, day, 9, tzinfo=UTC))


def test_a_holding_has_its_own_exchanges_last_day(
    client: TestClient, last_days_of_2026: Callable[[int], None]
) -> None:
    last_days_of_2026(1)
    _settings(client, tax_base="nominal")
    a = _account(client)
    _add(client, a, "2025-01-02", kind="deposit", amount=500_000)
    for symbol in ("LOSSA", "TEVA.TA", "CSPX.L"):
        _hold(client, a, symbol, 20_000, 80)

    def late(day: int) -> dict[str, bool]:
        last_days_of_2026(day)
        return {s: _sale(client, a, s)["late"] for s in ("LOSSA", "TEVA.TA", "CSPX.L")}

    got = _list(client)
    assert (got["safe_day"], got["late"]) == ("2026-12-30", False)
    assert got["slow"] == {"symbols": ["CSPX.L"], "safe_day": "2026-12-29", "late": False}
    assert late(29) == {"LOSSA": False, "TEVA.TA": False, "CSPX.L": False}
    assert late(30) == {"LOSSA": False, "TEVA.TA": False, "CSPX.L": True}
    assert _list(client)["slow"]["late"] is True
    assert late(31) == {"LOSSA": True, "TEVA.TA": True, "CSPX.L": True}


@pytest.mark.parametrize(
    ("bank", "safe", "slow", "late"),
    [("unknown", "30", "29", True), ("settlement", "30", "29", True), ("trade", "31", None, False)],
)
def test_the_banks_answer_moves_the_dates_and_no_amount(
    client: TestClient,
    last_days_of_2026: Callable[[int], None],
    bank: str,
    safe: str,
    slow: str | None,
    late: bool,
) -> None:
    last_days_of_2026(31)
    a = _account(client)
    _add(client, a, "2025-01-02", kind="deposit", amount=500_000)
    _add(client, a, OLD, kind="buy", symbol="DONE", units=100, amount=10_000)
    _add(client, a, "2026-12-31", kind="sell", symbol="DONE", units=100, amount=30_000)
    _hold(client, a, "CSPX.L", 20_000, 80)
    _hold(client, a, "LOSSA", 20_000, 80)
    dates = ("safe_day", "slow", "late", "late_symbols")
    before = {k: v for k, v in _list(client).items() if k not in dates}, _years(client)
    _settings(client, bank_year=bank)
    got = _list(client)
    assert (got["safe_day"], got["late"]) == (f"2026-12-{safe}", late)
    assert (got["slow"] and got["slow"]["safe_day"]) == (slow and f"2026-12-{slow}")
    assert _sale(client, a, "CSPX.L")["late"] is late
    assert {x["symbol"] for x in got["lines"]} == {"CSPX.L", "LOSSA"}
    assert got["late_symbols"] == (["CSPX.L", "LOSSA"] if late else [])
    assert ({k: v for k, v in got.items() if k not in dates}, _years(client)) == before
    last_days_of_2026(30)  # only the one whose own day is past
    assert _list(client)["late_symbols"] == (["CSPX.L"] if late else [])


def test_the_joint_saving_is_the_ledgers_own_once_all_are_written(
    client: TestClient, account: int
) -> None:
    before = (client.get("/api/ledger/transactions").json(), _years(client)[TODAY.year])
    got = _list(client)["together"]
    assert (client.get("/api/ledger/transactions").json(), _years(client)[TODAY.year]) == before
    assert (got["count"], got["loss"]) == (2, 27_018)
    assert (got["saving"], got["used"], got["left"]) == pytest.approx((5000, 20_000, 7018))
    assert got["fees"] == pytest.approx(18)
    for symbol, price, fee in (("LOSSA", 80, 8), ("LOSSB", 100, 10)):
        sold = {"kind": "sell", "symbol": symbol, "units": 100, "amount": 100 * price, "fee": fee}
        _add(client, account, TODAY, **sold)
    after = _years(client)[TODAY.year]
    assert before[1]["tax"] - after["tax"] == pytest.approx(got["saving"])
    assert after["carried_out"] == pytest.approx(got["left"])


def test_a_line_left_out_leaves_the_joint_saving_alone(client: TestClient, account: int) -> None:
    got = _list(client, (account, "lossb"), (account, "NOTHERE"))
    assert len(got["lines"]) == 2  # still a line, to be picked again
    assert (got["together"]["count"], got["together"]["saving"]) == (1, pytest.approx(3002))
    none = _list(client, (account, "LOSSA"), (account, "LOSSB"))["together"]
    assert set(none.values()) == {0}


def test_a_saving_must_pass_the_fee_and_the_threshold(client: TestClient, account: int) -> None:
    _settings(client, min_saving_ils=3500)
    got = _list(client)
    assert [x["symbol"] for x in got["lines"]] == ["LOSSB"]
    assert _why(got) == {"LOSSA": "Saves ₪3,002.00, less than ₪3,500.00 (Settings > Tax)"}
    terms = {"fee_min": 4000, "fee_pct": 0, "tax_exempt": None}
    client.put(f"/api/ledger/accounts/{account}/terms", json=terms)
    _settings(client, min_saving_ils=0)
    got = _list(client)
    assert [x["symbol"] for x in got["lines"]] == ["LOSSB"]  # 4,750 saved, a fee of 4,000
    assert _why(got)["LOSSA"] == "Saves ₪4,000.00, not more than its fee of ₪4,000.00"


def test_why_a_holding_that_is_down_saves_nothing(client: TestClient, account: int) -> None:
    fund = _account(client, "study_fund", "Fund")
    _add(client, fund, OLD, kind="deposit", amount=50_000)
    _hold(client, fund, "SHELTER", 20_000, 10)
    usd = {"kind": "buy", "currency": "USD", "symbol": "OLDUSD", "units": 100}
    _add(client, account, "1950-01-03", amount=90_000, **usd)
    client.put("/api/ledger/prices/OLDUSD", json={"day": str(TODAY), "price": 1})
    _add(client, account, OLD, kind="buy", symbol="NOPRICE", units=1, amount=400)
    model = _account(client, "model", "Try")
    _hold(client, model, "MODELS", 20_000, 10)
    got = _list(client)
    assert [x["symbol"] for x in got["lines"]] == ["LOSSB", "LOSSA"]
    assert _why(got) == {
        "SHELTER": "Its account pays no capital-gains tax, so its loss is not set against anything",
        "OLDUSD": "A lot has no shekel cost, so its loss is not known",
    }
    assert next(x for x in got["nothing"] if x["symbol"] == "SHELTER")["fall"] == 19_000
    assert "No price, not in the list: NOPRICE (A)" in got["warnings"]


def _rates(monkeypatch: pytest.MonkeyPatch, *rates: tuple[date, float]) -> None:
    days = np.array([(d - date(1970, 1, 1)).days for d, _ in rates], dtype=np.int64)
    fx = FxSeries(days, np.array([r for _, r in rates]), None, (), "official")

    def official(_: object) -> FxSeries:
        return fx

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", official)


def test_a_fall_of_the_dollar_alone_is_not_a_loss_by_the_law(
    client: TestClient, account: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """$10,000 bought at 4 shekels a dollar and still worth $10,000, with the dollar at 3."""
    _rates(monkeypatch, (date(2020, 1, 1), 4.0), (date(2025, 6, 1), 3.0))
    _hold(client, account, "FLAT", 10_000, 100, currency="USD")
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": None}
    client.put(f"/api/ledger/accounts/{account}/terms", json=terms)
    _settings(client, tax_base="law")
    got = _list(client)
    assert _why(got)["FLAT"] == (
        "By the law it is not a loss: only the exchange rate or the index fell"
    )
    assert next(x for x in got["nothing"] if x["symbol"] == "FLAT")["fall"] == 10_000
    _settings(client, tax_base="nominal")
    line = next(x for x in _list(client)["lines"] if x["symbol"] == "FLAT")
    assert (line["loss"], line["saving"]) == (10_000, pytest.approx(2500))


def test_with_no_gain_left_the_loss_is_carried_or_not_by_the_settings(client: TestClient) -> None:
    _settings(client, tax_base="nominal")
    a = _account(client)
    _hold(client, a, "LOSSA", 20_000, 80)
    got = _list(client)
    assert got["lines"] == []
    assert got["carries"] is True
    year = TODAY.year
    reason = f"Nothing left in {year} to set its loss against: it would"
    assert _why(got)["LOSSA"] == f"{reason} be carried on"
    _settings(client, STRICT, tax_base="nominal")
    got = _list(client)
    assert (got["carries"], _why(got)["LOSSA"]) == (False, f"{reason} not be carried on")
    _settings(client, {"set_off": False}, tax_base="nominal")
    assert _why(_list(client))["LOSSA"] == "Settings > Tax sets no loss against gains"


def test_losses_that_save_only_together_are_said(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A carried loss covers the year's gain; the second loss reaches the dividends. HALF is down
    too, but one of its lots has no shekel cost: its tax is not known, so it is not in the sum."""
    _rates(monkeypatch, (date(2020, 1, 1), 4.0))
    _settings(client, tax_base="nominal", min_saving_ils=0)
    a = _account(client)
    _add(client, a, OLD, kind="buy", symbol="DONE", units=100, amount=10_000)
    _add(client, a, TODAY, kind="sell", symbol="DONE", units=100, amount=20_000)
    _add(client, a, TODAY, kind="dividend", symbol="DONE", amount=8_000, tax=2_000)
    issuer = {"DONE": {"kind": "share", "country": "IL"}}
    assert client.put("/api/ledger/securities", json=issuer).status_code == 204
    carried = {"amount": 10_000, "year": TODAY.year}
    assert client.put("/api/ledger/carried-loss", json=carried).status_code < 300
    _hold(client, a, "ONE", 20_000, 100)
    _hold(client, a, "TWO", 20_000, 100)
    _hold(client, a, "HALF", 1_000, 1, currency="USD")
    early = {"kind": "buy", "currency": "USD", "symbol": "HALF", "units": 100, "amount": 1_000}
    _add(client, a, "1950-01-03", **early)
    got = _list(client)
    assert (got["lines"], len(got["nothing"])) == ([], 3)
    assert _why(got)["HALF"] == "A lot has no shekel cost, so its loss is not known"
    said = (
        "Each alone saves too little for the list, but sold with the lines picked they would "
        "take off ₪2,000.00 more: ONE, TWO"
    )
    assert said in got["warnings"]


def test_a_newer_lot_at_a_loss_is_a_note_with_what_it_needs(
    client: TestClient, account: int
) -> None:
    """WIN's old lot is up 40,000; 100 newer units, bought for 13,000, are down 5,040. UP is the
    other way round: its oldest lot is the one that is down, and the simulator sells it."""
    _hold(client, account, "NEWER", 1_000, 80)
    _add(client, account, "2025-05-05", kind="buy", symbol="NEWER", units=100, amount=13_000)
    _hold(client, account, "OLDER", 13_000, 80)
    _add(client, account, "2025-05-05", kind="buy", symbol="OLDER", units=100, amount=1_000)
    rows = {x["symbol"]: x for x in _list(client)["nothing"]}
    assert set(rows) == {"NEWER", "OLDER"}
    for symbol, oldest in (("NEWER", False), ("OLDER", True)):
        row = rows[symbol]
        assert (row["reason"], row["lots"]["oldest"]) == ("In profit as a whole", oldest)
        assert (row["lots"]["units"], row["lots"]["loss"]) == (100, pytest.approx(5008))
        assert row["lots"]["saving"] == pytest.approx(1252)
    # The oldest lot is what the simulator sells first; the newer one it cannot.
    assert _sale(client, account, "OLDER")["now"]["tax"] == pytest.approx(-1252)
    assert _sale(client, account, "NEWER")["now"]["tax"] > 0


def test_a_loss_bought_back_is_marked_or_not_counted_by_the_settings(
    client: TestClient, account: int
) -> None:
    """60 of LOSSA's 100 units were bought again three days ago, in a study fund."""
    fund = _account(client, "study_fund", "Fund")
    _add(client, fund, OLD, kind="deposit", amount=50_000)
    bought = {"kind": "buy", "symbol": "LOSSA", "units": 60, "amount": 60}
    _add(client, fund, TODAY - timedelta(days=3), **bought)

    def line(got: Any) -> Any:
        return next(x for x in got["lines"] if x["symbol"] == "LOSSA")

    got = _list(client)
    assert (got["bought_back"], got["bought_back_days"]) == ("mark", 7)
    marked = line(got)
    assert marked["saving"] == pytest.approx(3002)
    assert marked["at_risk"] == pytest.approx(0.6 * 12_008)
    assert marked["saving_without"] == pytest.approx(0.4 * 3002)
    assert got["together"]["saving_without"] == pytest.approx(0.25 * (15_010 + 0.4 * 12_008))
    sale = _sale(client, account, "LOSSA")
    assert (sale["bought_back"], sale["bought_back_days"]) == ("mark", 7)
    assert sale["now"]["at_risk"] == pytest.approx(marked["at_risk"])
    assert sale["now"]["tax_without"] == pytest.approx(-marked["saving_without"])
    # Fewer days than it was, or the lenient mode: a loss as any other.
    _settings(client, bought_back_days=2)
    assert line(_list(client))["at_risk"] == 0
    _settings(client, LENIENT, bought_back_days=7)
    got = _list(client)
    assert (got["bought_back"], line(got)["at_risk"]) == ("count", 0)
    # Strict, and the user's own pick over it.
    _settings(client, {**LENIENT, "foreign_first": True, "funds": False, **STRICT})
    got = _list(client)
    strict = line(got)
    assert (got["bought_back"], strict["loss"]) == ("exclude", pytest.approx(0.4 * 12_008))
    assert strict["saving"] == strict["saving_without"] == pytest.approx(0.4 * 3002)
    assert strict["at_risk"] == pytest.approx(0.6 * 12_008)
    row = next(x for x in client.get("/api/ledger/if-sold").json()["holdings"] if x["tax"] < 0)
    assert row["symbol"] == "LOSSA"
    assert row["tax"] == pytest.approx(-0.4 * 3002)
    _settings(client, bought_back="count")
    assert line(_list(client))["saving"] == pytest.approx(3002)


def test_a_loss_bought_back_whole_saves_nothing_when_it_is_not_counted(
    client: TestClient, account: int
) -> None:
    other = _account(client, name="B")
    _add(client, other, TODAY, kind="buy", symbol="LOSSA", units=100, amount=8000)
    _settings(client, bought_back="exclude")
    got = _list(client)
    assert _why(got) == {
        "LOSSA": "Bought again near today: ₪12,008.00 of its loss is not counted (Settings > Tax)"
    }
    assert [x["symbol"] for x in got["lines"]] == ["LOSSB"]


def test_a_small_buy_back_does_not_hide_the_real_reason(client: TestClient) -> None:
    """No gain this year: the one unit bought again is not why the loss saves nothing."""
    _settings(client, tax_base="nominal", bought_back="exclude")
    a, other = _account(client), _account(client, name="B")
    _hold(client, a, "LOSSA", 20_000, 80)
    _add(client, other, TODAY, kind="buy", symbol="LOSSA", units=1, amount=80)
    assert _why(_list(client))["LOSSA"].startswith("Nothing left in ")


def test_a_holding_up_as_a_whole_says_so_with_a_lot_bought_again(
    client: TestClient, account: int
) -> None:
    """An old lot down 5,000 and a newer one up 8,000, and 100 units bought in another account."""
    _hold(client, account, "MIXED", 13_000, 80)
    _add(client, account, "2025-05-05", kind="buy", symbol="MIXED", units=100, amount=0.01)
    other = _account(client, name="B")
    _add(client, other, TODAY, kind="buy", symbol="MIXED", units=100, amount=8000)
    row = next(x for x in _list(client)["nothing"] if x["symbol"] == "MIXED")
    assert row["reason"] == "In profit as a whole"
    lots = row["lots"]
    assert (lots["loss"], lots["at_risk"]) == (pytest.approx(5008), pytest.approx(5008))
    assert (lots["saving"], lots["saving_without"]) == (pytest.approx(1252), 0)
    _settings(client, bought_back="exclude")
    assert "MIXED" not in _why(_list(client))  # up, and no lot of it saves


def test_the_oldest_lots_alone_leave_the_new_ones_as_a_buy_back(
    client: TestClient, account: int
) -> None:
    """Sold whole nothing replaces the loss; sold alone, the units of three days ago do."""
    _hold(client, account, "AGAIN", 20_000, 80)
    recent = {"kind": "buy", "symbol": "AGAIN", "units": 100, "amount": 7_000}
    _add(client, account, TODAY - timedelta(days=3), **recent)
    got = next(x for x in _list(client)["lines"] if x["symbol"] == "AGAIN")
    assert got["at_risk"] == 0
    lots = got["lots"]
    assert (lots["oldest"], lots["at_risk"]) == (True, pytest.approx(lots["loss"]))
    alone = _sale(client, account, "AGAIN", 100)["now"]
    assert alone["at_risk"] == pytest.approx(lots["at_risk"])
    assert (alone["tax"], alone["tax_without"]) == (pytest.approx(-lots["saving"]), 0)


def test_strict_simulates_what_the_ledger_then_says(client: TestClient, account: int) -> None:
    """LOSSA sold today at a loss, not counted for the 100 units of three days ago. Selling those
    too leaves nothing that replaced it: the loss counts again, simulated and written."""
    _settings(client, bought_back="exclude")
    other = _account(client, name="B")
    recent = {"kind": "buy", "symbol": "LOSSA", "units": 100, "amount": 8000}
    _add(client, other, TODAY - timedelta(days=3), **recent)
    sold = {"kind": "sell", "symbol": "LOSSA", "units": 100, "amount": 8000}
    _add(client, account, TODAY, **sold)
    before = _years(client)[TODAY.year]
    assert before["at_risk"] == pytest.approx(12_000)
    got = _sale(client, other, "LOSSA")["now"]
    assert got["tax"] == pytest.approx(-3000)
    _add(client, other, TODAY, **sold)
    after = _years(client)[TODAY.year]
    assert after["tax"] - before["tax"] == pytest.approx(got["tax"])
    assert after["at_risk"] == 0


@pytest.mark.parametrize(("rule", "done"), [("mark", "at risk"), ("exclude", "not counted")])
def test_the_other_tables_name_a_loss_bought_back(
    client: TestClient, account: int, rule: str, done: str
) -> None:
    """The value if sold, the plan and the same money from each holding have no column for it."""
    _settings(client, bought_back=rule)
    other = _account(client, name="B")
    _add(client, other, TODAY, kind="buy", symbol="LOSSA", units=100, amount=8000)

    def notes(got: Any) -> list[str]:
        return [w for w in got["warnings"] if "bought again near today" in w]

    def note(name: str) -> str:
        return f"{name}: bought again near today, so its loss is {done}"

    assert [w.startswith(note("LOSSA")) for w in notes(client.get("/api/ledger/if-sold").json())]
    ask = {"account_id": account, "symbol": "LOSSB", "net": 1000}
    others = client.post("/api/ledger/sale", json=ask).json()
    assert [w.startswith(note("LOSSA (A)")) for w in notes(others)] == [True]
    # 1% of the total keeps some of B's units, which replace the ones A sells.
    client.put("/api/ledger/targets/holding", json={"weights": {"WIN": 99, "LOSSA": 1}})
    plan = client.post("/api/ledger/plan", json={"dimension": "holding", "mode": "with_sales"})
    assert plan.status_code == 200, plan.text
    assert [w.startswith(note("LOSSA")) for w in notes(plan.json())] == [True]
    _settings(client, bought_back="count")
    assert notes(client.get("/api/ledger/if-sold").json()) == []


def test_a_plan_that_sells_the_fund_too_leaves_no_loss_bought_back(
    client: TestClient, account: int
) -> None:
    """The fund's 100 units of LOSSA are the ones bought again, and the plan sells them first."""
    _settings(client, bought_back="exclude")
    fund = _account(client, "study_fund", "Fund")
    _add(client, fund, OLD, kind="deposit", amount=50_000)
    _add(client, fund, TODAY, kind="buy", symbol="LOSSA", units=100, amount=8000)
    client.put("/api/ledger/targets/holding", json={"weights": {"WIN": 100}})
    plan = client.post("/api/ledger/plan", json={"dimension": "holding", "mode": "with_sales"})
    assert plan.status_code == 200, plan.text
    got = plan.json()
    sales = [t for t in got["trades"] if t["symbol"] == "LOSSA" and t["side"] == "sell"]
    assert [(t["account_id"], t["units"]) for t in sales] == [(fund, 100), (account, 100)]
    assert sales[1]["tax"] == pytest.approx(-3002)
    assert not [w for w in got["warnings"] if "bought again near today" in w]


@pytest.mark.parametrize(
    ("utc", "year", "left", "late"),
    [
        (datetime(2026, 12, 30, 12, tzinfo=UTC), 2026, 1, False),
        (datetime(2026, 12, 31, 21, 59, tzinfo=UTC), 2026, 0, True),
        (datetime(2026, 12, 31, 22, 30, tzinfo=UTC), 2027, 364, False),  # 00:30 in Israel
    ],
)
def test_the_tax_year_is_israels_date_whatever_is_typed_ahead(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    utc: datetime,
    year: int,
    left: int,
    late: bool,
) -> None:
    _clock(monkeypatch, utc)
    a = _account(client)
    _add(client, a, "2027-03-01", kind="deposit", amount=1000)  # typed ahead
    got = _list(client)
    assert (got["year"], got["days_left"], got["late"]) == (year, left, late)


def test_a_recorded_loss_bought_back_moves_its_year_only_when_the_user_says_so(
    client: TestClient, account: int
) -> None:
    """Sold at a loss of 1,000 on 2025-06-10, half of it bought again five days later; the loss is
    carried to this year."""
    _hold(client, account, "BACK", 2_000, 10)
    _add(client, account, "2025-06-10", kind="sell", symbol="BACK", units=100, amount=1_000)
    plain = _years(client)
    _add(client, account, "2025-06-15", kind="buy", symbol="BACK", units=50, amount=500)
    marked = _years(client)
    y25, now = marked[2025], marked[TODAY.year]
    for year in (2025, TODAY.year):
        assert {**marked[year], "at_risk": 0, "more_without": 0} == plain[year]
    assert (y25["at_risk"], y25["more_without"]) == (pytest.approx(500), 0)
    # It is this year that the carried loss lowers, and this year that owes more without it.
    assert (now["at_risk"], now["more_without"]) == (0, pytest.approx(125))
    _settings(client, bought_back="exclude")
    strict = _years(client)
    assert (strict[2025]["losses"], strict[2025]["at_risk"]) == (
        pytest.approx(-500),
        pytest.approx(500),
    )
    assert strict[TODAY.year]["tax"] - now["tax"] == pytest.approx(125)
    assert strict[TODAY.year]["more_without"] == 0


def test_dollars_need_the_dollar_rate(
    client: TestClient, account: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(_: object) -> object:
        raise DataUnavailableError("no rate")

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", missing)
    assert len(_list(client)["lines"]) == 2  # a portfolio in shekels alone needs none
    _add(client, account, OLD, kind="deposit", currency="USD", amount=9)
    got = client.post("/api/ledger/year-end", json={})
    assert got.status_code == 422
    assert "dollar rate" in got.json()["detail"]


def test_an_empty_ledger_has_nothing_to_list(client: TestClient) -> None:
    got = _list(client)
    assert (got["lines"], got["nothing"], got["together"]["count"]) == ([], [], 0)
