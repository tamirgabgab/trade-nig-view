"""RM4 (ADR 0228): the daily check through the app: one message in the notification centre and on
Today, nothing of the portfolio in Telegram's, the US assets, the idle cash and the ledger's
health."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import ledger_guard, ledger_performance
from app.api.ledger_allocation import Today
from app.data.bar_service import BarService
from app.data.corporate_actions import Event
from app.data.trading_calendar import nyse_last_close
from app.errors import DataUnavailableError
from app.ledger import performance as perf
from app.models.settings import GUARD_RULES
from app.models.symbols import SymbolInfo

CLOSE = nyse_last_close(datetime.now(UTC).timestamp())
SESSION = datetime.fromtimestamp(CLOSE, UTC).date()


@pytest.fixture(autouse=True)
def _settled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Yahoo has no event, and at any hour the test's old bars are the session's: also in the half
    hour after a close, and when a close comes between the import and the test."""
    _yahoo(monkeypatch, [])
    monkeypatch.setattr("app.ledger.guard.GIVE_UP_S", 0.0)
    monkeypatch.setattr("app.ledger.guard.GRACE_S", 0.0)

    def close(_: float) -> int:
        return CLOSE

    monkeypatch.setattr("app.ledger.guard.nyse_last_close", close)


def _yahoo(monkeypatch: pytest.MonkeyPatch, events: list[Event] | None) -> None:
    """Yahoo's corporate actions of every symbol; None: it does not answer."""

    def actions(_: object, info: SymbolInfo, start: date, end: date) -> tuple[list[Event], date]:
        if events is None:
            raise DataUnavailableError("Yahoo is paused")
        return events, end

    monkeypatch.setattr("app.data.bar_service.BarService.yahoo_actions", actions)


def _account(
    client: TestClient, kind: str = "brokerage", currency: str = "ILS", name: str = "A"
) -> int:
    made = client.post(
        "/api/ledger/accounts", json={"name": name, "currency": currency, "kind": kind}
    )
    assert made.status_code == 201, made.text
    return int(made.json()["id"])


def _add(client: TestClient, account: int, **body: object) -> None:
    made = client.post("/api/ledger/transactions", json={"account_id": account, **body})
    assert made.status_code == 201, made.text


def _get(client: TestClient, path: str) -> Any:
    got = client.get(f"/api/ledger/{path}")
    assert got.status_code == 200, got.text
    return got.json()


def _brokerage(client: TestClient) -> int:
    """5,000 shekels in, 10 AAA bought for $1,010 at the day's rate (a dollar deposit first)."""
    a = _account(client)
    _add(client, a, kind="deposit", currency="ILS", amount=5000, day="2026-01-26")
    _add(client, a, kind="deposit", currency="USD", amount=1010, day="2026-01-26")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=101, day="2026-01-26")
    return a


def _settings(client: TestClient, **portfolio: object) -> None:
    doc = client.get("/api/settings").json()
    doc["settings"]["portfolio"] |= portfolio
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    put = client.put("/api/settings", json=body)
    assert put.status_code == 200, put.text


def _check(client: TestClient) -> int:
    done = client.post("/api/ledger/guard/check")
    assert done.status_code == 200, done.text
    return int(done.json()["messages"])


def _messages(client: TestClient) -> list[Any]:
    return [m for m in client.get("/api/inbox").json()["messages"] if m["kind"] == "portfolio"]


def _rule(client: TestClient, name: str) -> Any:
    return next(c for c in _get(client, "risk")["checks"] if c["rule"] == name)


def test_a_crossed_rule_is_told_once_in_the_centre_and_on_today(client: TestClient) -> None:
    _brokerage(client)
    _settings(client, guard_rules=["holding"])
    before = _rule(client, "holding")
    assert (before["fired"], before["speaks"], before["told"]) == (True, True, None)
    assert before["again_below"] == pytest.approx(0.19)
    assert _check(client) == 1
    (message,) = _messages(client)
    assert message["title"] == "Portfolio: One holding above 20.00%"
    assert message["body"].startswith("AAA ")
    assert message["link"] == {"view": "portfolio", "tab": "risk", "symbol": None, "settings": None}
    assert [m["title"] for m in client.get("/api/today").json()["fired"]] == [message["title"]]
    assert _rule(client, "holding")["told"] == SESSION.isoformat()
    assert _get(client, "risk")["checked"] == SESSION.isoformat()
    assert _check(client) == 0
    assert len(_messages(client)) == 1
    # Raised above the holding's share, the rule is armed again, and lowered it speaks anew. The
    # same session, rule and item: the centre keeps the one message.
    _settings(client, warn_holding_pct=90)
    assert _check(client) == 0
    assert _rule(client, "holding")["told"] is None


def test_at_first_only_the_three_that_matter_speak(client: TestClient) -> None:
    _brokerage(client)  # one holding, one sector, all of the five largest: every rule is above
    client.put(
        "/api/ledger/targets/asset_type",
        json={"weights": {"Stocks": 100}, "active": True},
    )
    _check(client)
    titles = " ".join(m["title"] for m in _messages(client))
    assert "One holding" in titles
    assert "The ledger needs a look" in titles  # the test bars are old
    assert not [w for w in ("currency", "sector", "five", "target", "VaR") if w in titles]
    _settings(client, guard_rules=list(GUARD_RULES), warn_top5_pct=30)
    _check(client)
    titles = " ".join(m["title"] for m in _messages(client))
    assert "The five largest holdings above 30.00% together" in titles
    assert "A group more than 5.00% from its target" in titles


def test_telegram_is_off_and_when_on_says_nothing_of_the_portfolio(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[tuple[str, str]] = []

    def enqueue(_: object, key: str, text: str) -> None:
        sent.append((key, text))

    monkeypatch.setattr("app.notify.service.Notifier.enqueue_text", enqueue)
    secret = _account(client, name="Zanzibar 98765")
    _add(client, secret, kind="deposit", currency="USD", amount=98765, day="2026-01-26")
    _add(client, secret, kind="buy", currency="USD", symbol="AAA", units=900, price=101,
         day="2026-01-26")  # fmt: skip
    assert _check(client) == 3  # one holding, the US assets, the ledger (old bars)
    assert sent == []
    _settings(client, guard_telegram=True, guard_rules=[])
    assert _check(client) == 0
    _settings(client, guard_rules=["holding", "us_assets", "health"])
    assert _check(client) == 3
    ((key, text),) = sent
    assert text == "ChartLab: 3 portfolio rules were crossed. Open ChartLab to see."
    assert key.startswith(f"guard:{SESSION}:")


def test_the_us_assets_follow_the_country_the_user_set(client: TestClient) -> None:
    a = _account(client, currency="USD")
    _add(client, a, kind="deposit", currency="USD", amount=100_000, day="2026-01-26")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=700, price=101,
         day="2026-01-26")  # fmt: skip
    risk = _get(client, "risk")
    us = risk["us_assets"]
    (line,) = us["lines"]
    assert (line["symbol"], line["checked"]) == ("AAA", False)
    assert us["total"] == pytest.approx(line["value"])
    assert us["limit"] == 60_000
    assert us["cash"] == 0
    rule = _rule(client, "us_assets")
    assert rule["value"] == pytest.approx(us["total"])
    assert (rule["threshold"], rule["again_below"]) == (60_000, 57_000)
    terms = {"us_broker": True}
    assert client.put(f"/api/ledger/accounts/{a}/terms", json=terms).status_code == 204
    assert _get(client, "terms")[str(a)]["us_broker"] is True
    marked = _get(client, "risk")["us_assets"]
    assert marked["cash"] == pytest.approx(100_000 - 70_700)
    assert marked["total"] == pytest.approx(us["total"])  # the cash is not in the sum
    issuer = {"kind": "fund", "country": "other"}
    assert client.put("/api/ledger/securities", json={"AAA": issuer}).is_success
    assert _get(client, "risk")["us_assets"]["lines"] == []


def test_the_idle_cash_and_what_a_year_of_it_would_earn(e2e_client: TestClient) -> None:
    client = e2e_client
    a = _account(client)
    _add(client, a, kind="deposit", currency="ILS", amount=5000, day="2026-01-26")
    fund = _account(client, "study_fund", name="Fund")
    _add(client, fund, kind="balance", currency="ILS", amount=70_000, day="2026-01-26")
    # Money no buy is waiting for: a Cash account's, and a fund's with only its deposits typed.
    for kind, amount in (("cash", 20_000), ("study_fund", 10_000)):
        other = _account(client, kind, name=f"{kind} 2")
        _add(client, other, kind="deposit", currency="ILS", amount=amount, day="2026-01-26")
    traded = _account(client, "cash", name="cash 3")  # but this one buys securities
    _add(client, traded, kind="deposit", currency="ILS", amount=3000, day="2026-01-26")
    _add(client, traded, kind="buy", currency="ILS", symbol="NOBARS", units=10, price=100,
         day="2026-01-26")  # fmt: skip
    risk = _get(client, "risk")
    idle = risk["idle_cash"]
    assert idle["ils"] == pytest.approx(7000)  # the fund's own cash is not the user's to invest
    assert idle["usd"] == pytest.approx(0)
    total = _get(client, "allocation")["total"]
    assert total == pytest.approx(108_000)
    assert idle["weight"] == pytest.approx(7000 / total)
    series = client.get("/api/macro/series/boi_rate").json()
    assert idle["rate"] == pytest.approx(series["points"][-1]["value"] / 100)
    assert idle["earns"] == pytest.approx(7000 * idle["rate"])


def test_the_health_lists_what_to_fix_and_reads_no_split_itself(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    a = _brokerage(client)
    _add(client, a, kind="buy", currency="USD", symbol="NOBARS", units=1, price=50,
         day="2026-01-27")  # fmt: skip
    got = _get(client, "health")
    assert got["checked"] is None
    kinds = {(i["kind"], i["symbol"] or i["currency"]) for i in got["issues"]}
    assert kinds == {("stale_price", "AAA"), ("no_price", "NOBARS"), ("cash", "USD")}
    day = date(2026, 1, 28)
    _yahoo(monkeypatch, [Event("split", day, 2.0), Event("dividend", day, 0.1)])
    assert "split" not in {i["kind"] for i in _get(client, "health")["issues"]}
    _check(client)
    splits = [i for i in _get(client, "health")["issues"] if i["kind"] == "split"]
    assert {(i["account_id"], i["day"], i["ratio"]) for i in splits} == {(a, "2026-01-28", 2.0)}
    # Yahoo not answering keeps what the last check read; the split typed is no issue any more.
    _yahoo(monkeypatch, None)
    _check(client)
    assert "AAA" in {i["symbol"] for i in _get(client, "health")["issues"] if i["kind"] == "split"}
    _add(client, a, kind="split", currency="USD", symbol="AAA", ratio=2, day="2026-01-28")
    assert "AAA" not in {
        i["symbol"] for i in _get(client, "health")["issues"] if i["kind"] == "split"
    }


def test_the_check_reads_the_ledger_as_of_the_session(client: TestClient) -> None:
    """A buy dated after the session is the next check's."""
    a = _account(client)
    ahead = (SESSION + timedelta(days=1)).isoformat()
    _add(client, a, kind="deposit", currency="USD", amount=1010, day=ahead)
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=101, day=ahead)
    assert _check(client) == 0
    state = json.loads(client.app.state.ledger.guard_state())  # type: ignore[attr-defined]
    assert (state["checked"], state["told"], state["splits"]) == (SESSION.isoformat(), {}, {})


def test_a_split_after_the_session_does_not_shrink_the_holding(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bars are adjusted for it already, and the units of the session are the old ones; an
    account that typed it by the session has the new ones."""
    for name in ("A", "B"):
        a = _account(client, currency="USD", name=name)
        _add(client, a, kind="deposit", currency="USD", amount=1500, day="2026-01-26")
        _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=101,
             day="2026-01-26")  # fmt: skip
    app: Any = client.app
    deps = (app.state.ledger, app.state.universe, app.state.bar_service, app.state.macro_service)

    def held(day: date | None) -> float:
        return sum(p.value for p in Today(*deps, day).lines if p.symbol == "AAA")

    today = date.today()
    session = today - timedelta(days=1)
    before = held(session)
    for account, day in zip(_get(client, "accounts"), (session, today), strict=True):
        _add(client, account["id"], kind="split", currency="USD", symbol="AAA", ratio=4,
             day=day.isoformat())  # fmt: skip
    assert held(None) == pytest.approx(4 * before)
    assert held(session) == pytest.approx(4 * before)
    # Bars read before the split are not adjusted for it yet: nothing to undo.
    monkeypatch.setattr("app.api.ledger_performance.ts_to_date", lambda _: session)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    assert held(session) == pytest.approx(before / 2 + 2 * before)


def test_a_split_after_the_session_leaves_a_typed_price_as_it_was(client: TestClient) -> None:
    """10 units at a typed 100 are 1,000 on the session, whatever is typed of a later day."""
    a, today = _account(client, currency="USD"), date.today()
    _add(client, a, kind="opening_lot", currency="USD", symbol="NOBARS", units=10, amount=900,
         day="2026-01-26")  # fmt: skip
    client.put("/api/ledger/prices/NOBARS", json={"day": "2026-01-26", "price": 100})
    _add(client, a, kind="split", currency="USD", symbol="NOBARS", ratio=4, day=today.isoformat())
    app: Any = client.app
    deps = (app.state.ledger, app.state.universe, app.state.bar_service, app.state.macro_service)
    for day, units, price in ((None, 40, 25), (today - timedelta(days=1), 10, 100)):
        (line,) = Today(*deps, day).lines
        assert (line.units, line.price) == (units, price)


def test_without_a_dollar_rate_what_was_told_of_stays(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _brokerage(client)
    _settings(client, guard_rules=["holding"])
    assert _check(client) == 1

    def none(_: object) -> None:
        raise DataUnavailableError("The Bank of Israel does not answer")

    with monkeypatch.context() as patch:
        patch.setattr("app.api.ledger_performance.official_usd_ils", none)
        _settings(client, warn_holding_pct=100)  # with a rate, the holding would be back below it
        assert _check(client) == 0
    assert _rule(client, "holding")["told"] == SESSION.isoformat()


def test_a_shekel_portfolio_needs_no_dollar_rate(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def none(_: object) -> None:
        raise DataUnavailableError("The Bank of Israel does not answer")

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", none)
    a = _account(client)
    _add(client, a, kind="opening_lot", currency="ILS", symbol="NOBARS", units=10, amount=100,
         day="2026-01-05")  # fmt: skip
    price = {"day": SESSION.isoformat(), "price": 12}
    assert client.put("/api/ledger/prices/NOBARS", json=price).is_success
    _settings(client, guard_rules=["holding"])
    assert _check(client) == 1


def test_a_band_wider_than_the_limit_still_lets_the_rule_speak_again(client: TestClient) -> None:
    _brokerage(client)
    _settings(client, guard_band_pct=20, warn_drift_pct=5, warn_holding_pct=20)
    assert _rule(client, "drift")["again_below"] == pytest.approx(0.025)
    assert _rule(client, "holding")["again_below"] == pytest.approx(0.10)


def test_the_health_told_is_the_one_on_the_page(client: TestClient) -> None:
    """A price typed today, after the session: the page has nothing to fix, and no message says
    otherwise."""
    a = _account(client, currency="ILS")
    lot = {"kind": "opening_lot", "currency": "ILS", "units": 10, "amount": 100}
    _add(client, a, symbol="NOBARS", day="2026-01-05", **lot)
    today = datetime.now(UTC).date().isoformat()
    body = {"day": today, "price": 12}
    assert client.put("/api/ledger/prices/NOBARS", json=body).is_success
    assert _get(client, "health")["issues"] == []
    _settings(client, guard_rules=["health"])
    assert _check(client) == 0


def test_an_empty_ledger_has_no_issue_and_no_message(client: TestClient) -> None:
    assert _check(client) == 0
    assert _get(client, "health")["issues"] == []
    risk = _get(client, "risk")
    assert risk["idle_cash"]["weight"] == 0
    assert not [c for c in risk["checks"] if c["fired"]]


def test_the_check_reads_no_close_after_its_session(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RM11's review: a session checked a day late took the next day's fall into it."""
    a = _account(e2e_client, currency="USD")
    for symbol in ("AAPL", "SPY"):
        _add(
            e2e_client,
            a,
            kind="buy",
            currency="USD",
            symbol=symbol,
            units=10,
            price=100,
            day="2025-01-06",
        )
    state = cast("FastAPI", e2e_client.app).state
    whole = ledger_performance.from_bars
    last = whole(state.bar_service, state.universe.resolve("AAPL"))
    assert last is not None
    session = date.fromordinal(int(last.days[-2]))

    def shares(cut: bool) -> dict[str, float]:
        def bars(service: BarService, info: SymbolInfo) -> perf.Prices | None:
            p = whole(service, info)
            assert p is not None
            close = np.append(p.close[:-1], p.close[-1] * 0.75)
            n = len(p.days) - cut
            return replace(p, days=p.days[:n], close=close[:n], adj=close[:n])

        monkeypatch.setattr(ledger_performance, "from_bars", bars)
        got = ledger_guard.read(
            state.ledger,
            state.universe,
            state.bar_service,
            state.macro_service,
            state.live.get(),
            session,
            {},
        )
        assert got is not None
        return dict(got.values["var_share"] or {})

    assert shares(cut=False) == shares(cut=True) != {}


def test_the_check_waits_for_no_symbol_of_a_model_account(client: TestClient) -> None:
    real, model = _brokerage(client), _account(client, kind="model", currency="USD", name="M")
    _add(
        client,
        model,
        kind="buy",
        currency="USD",
        symbol="BBB",
        units=1,
        price=100,
        day="2026-01-26",
    )
    asked: list[str] = []

    class Service:
        def history(self, info: SymbolInfo, *_: object, **__: object) -> object:
            asked.append(info.symbol)
            raise DataUnavailableError("Yahoo is paused")

    state = cast("FastAPI", client.app).state
    service = cast("BarService", Service())
    assert not ledger_guard.refresh(state.ledger, state.universe, service, SESSION, 0.0)
    assert (real, asked) == (1, ["AAA"])
