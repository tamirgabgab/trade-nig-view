"""WV6 (ADR 0270): one day's page. ``/api/ledger/day`` says what the day's square says, and
``/api/day`` gathers the rest of it, each thing on its own exchange's date."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.agent.journal import JournalRow
from app.api import day as day_api
from app.api import ledger_one_day
from app.api.ledger_allocation import israel_today
from app.data.bar_service import BarService
from app.data.news import Headline
from app.models.bars import Interval, date_to_ts
from app.storage.decisions import Decisions
from app.storage.inbox import Inbox, Link, NewMessage
from app.tools import catalog
from tests.api.test_journal import MORNING, NOW, at, journal, record
from tests.api.test_ledger_decisions import account, add, held
from tests.api.test_ledger_explain import check


def _state(client: TestClient) -> Any:
    return client.app.state  # type: ignore[attr-defined]


def _ok(client: TestClient, path: str, **params: Any) -> dict[str, Any]:
    got = client.get(path, params=params)
    assert got.status_code == 200, got.text
    return got.json()


def _at(text: str) -> float:
    return datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp()


# The portfolio's part

#: The first deposit, a day after it, a sale and a buy, a tax row, a weekend, a typed balance.
DAYS = ("2024-02-05", "2024-02-06", "2025-03-03", "2025-03-04", "2025-03-08", "2025-06-30")


@pytest.mark.parametrize("currency", ["ILS", "USD"])
def test_a_day_is_its_square_whatever_the_account(e2e_client: TestClient, currency: str) -> None:
    accounts = held(e2e_client)
    for one in (None, *accounts):
        asked = {"currency": currency} | ({} if one is None else {"account_id": one})
        whole = _ok(e2e_client, "/api/ledger/performance", **asked)
        for day in DAYS:
            got = _ok(e2e_client, "/api/ledger/day", day=day, **asked)
            if day not in whole["days"]:
                assert (got["value"], got["ret"], got["causes"]) == (None, None, [])
                continue
            i = whole["days"].index(day)
            value, invested = [0.0, *whole["value"]], [0.0, *whole["invested"]]
            put_in = invested[i + 1] - invested[i]
            made = value[i + 1] - value[i] - put_in
            assert got["value"] == pytest.approx(whole["value"][i])
            assert got["put_in"] == pytest.approx(put_in, abs=1e-6)
            assert got["made"] == pytest.approx(made, abs=1e-6)
            before = whole["growth"][i - 1] if i else 1.0
            assert got["ret"] == pytest.approx(whole["growth"][i] / before - 1, abs=1e-9)
            assert sum(c["amount"] for c in got["causes"]) == pytest.approx(made, abs=1e-4)
            assert sum(c["share"] for c in got["causes"]) == pytest.approx(got["ret"], abs=1e-9)
            anchored = {a["day"] for a in whole["anchors"] if a["anchored"]}
            assert got["balance"] == (day in anchored)
            check(said(got["made_of"]), day)
            assert got["made_of"]["value"] == pytest.approx(got["made"], abs=1e-6)
            check(said(got["ret_of"]), day)
            assert got["ret_of"]["value"] == pytest.approx(100 * got["ret"], abs=1e-7)
            now, *less = got["made_of"]["parts"] or [got["made_of"]]
            assert now["value"] == pytest.approx(got["value"])
            assert (now["mark"] is not None) == got["balance"]
            others = {f["label"]: f["value"] for f in less}
            assert others.get("Worth the day before", 0) == pytest.approx(value[i], abs=1e-6)
            money = others.get("Money in", 0) + others.get("Money out", 0)
            assert money == pytest.approx(put_in, abs=1e-6)


def said(fact: Any) -> Any:
    """``fact`` without what it leaves null or empty, as ``/ledger/explain`` sends one."""
    kept = {k: v for k, v in fact.items() if v is not None and v != []}
    return kept | ({"parts": [said(p) for p in kept["parts"]]} if "parts" in kept else {})


def test_a_days_rows_and_each_holdings_own_close(e2e_client: TestClient) -> None:
    held(e2e_client)
    got = _ok(e2e_client, "/api/ledger/day", day="2025-03-03")
    assert [(t["kind"], t["symbol"]) for t in got["transactions"]] == [
        ("sell", "AAPL"),
        ("buy", "SPY"),
    ]
    bars = _ok(e2e_client, "/api/bars", symbol="AAPL", interval="1D", adjusted=False)["bars"]
    i = next(k for k, b in enumerate(bars) if b["time"] == "2025-03-03")
    aapl = next(c for c in got["causes"] if c["name"] == "AAPL")
    assert aapl["move"] == pytest.approx(bars[i]["close"] / bars[i - 1]["close"] - 1)
    # A Saturday: no close of its own, and the one before it is never shown in its place.
    weekend = _ok(e2e_client, "/api/ledger/day", day="2025-03-08")
    assert all(c["move"] is None for c in weekend["causes"])


def test_a_day_ahead_and_an_unknown_account_are_refused(client: TestClient) -> None:
    ahead = (israel_today() + timedelta(days=1)).isoformat()
    assert client.get("/api/ledger/day", params={"day": ahead}).status_code == 422
    assert client.get("/api/day", params={"day": ahead}).status_code == 422
    assert client.get("/api/day", params={"day": "1989-12-31"}).status_code == 422
    asked = {"day": "2026-01-05", "account_id": 9}
    assert client.get("/api/ledger/day", params=asked).status_code == 404
    empty = _ok(client, "/api/ledger/day", day="2026-01-05")
    assert (empty["since"], empty["value"], empty["transactions"]) == (None, None, [])


def test_after_midnight_in_israel_today_is_a_day_though_utc_is_still_behind(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    held(e2e_client)
    utc = datetime.now(UTC).date()
    whole = _ok(e2e_client, "/api/ledger/performance")
    assert whole["days"][-1] == utc.isoformat()
    ahead = utc + timedelta(days=1)
    monkeypatch.setattr(ledger_one_day, "israel_today", lambda: ahead)
    got = _ok(e2e_client, "/api/ledger/day", day=ahead.isoformat())
    assert got["value"] == pytest.approx(whole["value"][-1])
    assert got["made"] == pytest.approx(0, abs=1e-6)


# The rest of it


def test_what_fired_is_of_its_exchanges_day_and_a_purged_day_is_not_a_quiet_one(
    client: TestClient,
) -> None:
    inbox = cast("Inbox", _state(client).inbox)
    assert _ok(client, "/api/day", day="2026-11-19")["kept_from"] is None
    late = _at("2026-11-19T22:30")  # 00:30 of the 20th in Israel, 17:30 of the 19th in New York
    inbox.add(
        [
            NewMessage(kind="alert", title="AAPL", created=late, link=Link(symbol="AAPL")),
            NewMessage(kind="portfolio", title="A rule", created=late),
            NewMessage(kind="app", title="Could not save", created=late),
            NewMessage(
                kind="watcher", title="Opened", created=late - 7 * 3600, link=Link(symbol="SPY")
            ),
        ]
    )
    session = _ok(client, "/api/day", day="2026-11-19")
    assert [m["title"] for m in session["fired"]] == ["Opened", "AAPL"]
    assert [m["title"] for m in _ok(client, "/api/day", day="2026-11-20")["fired"]] == ["A rule"]
    assert session["kept_from"] == late - 7 * 3600


def _decision(symbol: str, time: float, **rest: Any) -> dict[str, Any]:
    body = {"symbol": symbol, "side": "long", "time": int(time), "entered": True, "entry": 100.0}
    return body | {"stop": 95.0, "target": 110.0, "confidence": 60, "note": "why"} | rest


def test_a_decision_stands_as_recorded_and_what_came_later_is_apart(client: TestClient) -> None:
    decisions = cast("Decisions", _state(client).decisions)
    made = _at("2026-11-16T15:00")
    a, b, c = "a" * 12, "b" * 12, "c" * 12
    decisions.append(a, "decision", int(made), _decision("AAPL", made))
    decisions.append(a, "note", int(made) + 60, {"text": "the same day"})
    decisions.append(b, "decision", int(made), _decision("AAPL", made, side="short"))
    decisions.append(b, "void", int(made) + 90, {"text": "typed wrong"})
    before = made - 3 * 86_400
    decisions.append(c, "decision", int(before), _decision("SPY", before))
    known = int(_at("2026-11-16T21:00"))
    decisions.append(c, "outcome", known, {"code": "stop", "r": -1.0, "known_at": known})
    ends = int(_at("2026-11-18T21:00"))
    decisions.append(a, "outcome", ends, {"code": "target", "r": 2.0, "known_at": ends})
    decisions.append(a, "note", int(_at("2026-11-19T15:00")), {"text": "too early"})

    got = _ok(client, "/api/day", day="2026-11-16")
    assert [(d["id"], d["side"], d["added"], d["void"]) for d in got["decisions"]] == [
        (a, "long", ["the same day"], None),
        (b, "short", [], "typed wrong"),
    ]
    assert [(d["id"], d["code"], d["r"]) for d in got["closed"]] == [(c, "stop", -1.0)]
    assert [(x["id"], x["day"], x["kind"], x["r"], x["text"]) for x in got["later"]] == [
        (a, "2026-11-18", "outcome", 2.0, ""),
        (a, "2026-11-19", "note", None, "too early"),
    ]
    # Nothing of the end is said of the day itself, and the day it ended has it.
    assert "target" not in {d.get("code") for d in got["closed"]}
    assert [d["id"] for d in _ok(client, "/api/day", day="2026-11-18")["closed"]] == [a]


def test_an_outcome_the_journal_has_not_joined_yet_is_said_and_not_kept(
    e2e_client: TestClient,
) -> None:
    state = _state(e2e_client)
    service = cast("BarService", state.bar_service)
    service.history(service.resolve("AAPL"), Interval.MIN1)
    at(e2e_client, MORNING)
    made = record(e2e_client)
    at(e2e_client, MORNING + timedelta(minutes=30))  # its hour is not over
    assert _ok(e2e_client, "/api/day", day="2026-11-20")["closed"] == []
    at(e2e_client, NOW)
    (got,) = _ok(e2e_client, "/api/day", day="2026-11-20")["closed"]
    assert [r.kind for r in cast("Decisions", state.decisions).rows()] == ["decision"]
    (entry,) = journal(e2e_client)["entries"]
    assert (got["code"], got["r"]) == (entry["outcome"]["code"], entry["outcome"]["r"])
    assert made["symbol"] == got["symbol"]
    assert _ok(e2e_client, "/api/day", day="2026-11-20")["closed"] == [got]


def test_the_arrows_skip_an_empty_day_and_stop_at_a_note_or_a_transaction(
    client: TestClient,
) -> None:
    def near(day: str) -> tuple[str | None, str | None]:
        got = _ok(client, "/api/day", day=day)
        return got["previous"], got["next"]

    # Friday 20/11/2026, the weekend, Monday: both exchanges are closed on the two days.
    assert near("2026-11-20") == ("2026-11-19", "2026-11-23")
    assert near("2026-11-21") == ("2026-11-20", "2026-11-23")
    saved = client.put("/api/journal/days/2026-11-21", json={"revision": 0, "text": "A thought"})
    assert saved.status_code == 200
    add(client, account(client, "Broker"), "deposit", "2026-11-22", amount=100)
    assert near("2026-11-20")[1] == "2026-11-21"
    assert near("2026-11-23")[0] == "2026-11-22"
    today = israel_today().isoformat()
    assert near(today)[1] is None
    # Christmas in New York, a session in Tel Aviv.
    assert _ok(client, "/api/day", day="2025-12-25")["markets"] == [
        {"name": "New York", "open": False},
        {"name": "Tel Aviv", "open": True},
    ]


def test_only_a_bar_of_the_day_moves_and_the_largest_come_first(e2e_client: TestClient) -> None:
    got = _ok(e2e_client, "/api/day", day="2026-11-19")
    moves = [abs(m["change_pct"]) for m in got["movers"]]
    assert moves
    assert moves == sorted(moves, reverse=True)
    assert len(moves) <= 8
    assert len(moves) <= got["with_bar"] <= got["watched"]
    first = got["movers"][0]
    assert not {m["symbol"] for m in got["movers"]} & {m["symbol"] for m in got["indexes"]}
    asked = {"symbol": first["symbol"], "interval": "1D", "adjusted": False}
    bars = _ok(e2e_client, "/api/bars", **asked)["bars"]
    i = next(k for k, b in enumerate(bars) if b["time"] == "2026-11-19")
    want = (bars[i]["close"] / bars[i - 1]["close"] - 1) * 100
    assert first["change_pct"] == pytest.approx(want)
    # The bars end on 20/11/2026: a later day has none, and shows none of the last one's.
    after = _ok(e2e_client, "/api/day", day="2026-12-01")
    assert (after["movers"], after["with_bar"]) == ([], 0)


def test_a_headline_after_the_close_is_of_the_next_session(e2e_client: TestClient) -> None:
    state = _state(e2e_client)
    add(e2e_client, account(e2e_client, "Broker"), "buy", "2026-11-02", symbol="AAPL", units=1,
        price=100)  # fmt: skip
    times = {
        1: "2026-11-18T22:00",  # after the 18th's close: the 19th's
        2: "2026-11-19T15:00",
        3: "2026-11-19T21:00",  # the close itself
        4: "2026-11-19T21:01",
    }
    cache = state.news._cache
    names = [
        Headline(i, int(_at(t)), f"Headline {i}", "benzinga", f"https://x/{i}", ("AAPL",))
        for i, t in times.items()
    ]
    first, last = int(_at("2026-11-10T00:00")), int(_at("2026-11-21T00:00"))
    cache.store(["AAPL"], first, last, names)
    got = _ok(e2e_client, "/api/day", day="2026-11-19")
    assert [h["id"] for h in got["headlines"]] == [3, 2, 1]
    assert got["headlines"][0]["symbols"] == ["AAPL"]
    assert "AAPL" not in got["no_headlines"]
    # A day outside what was downloaded says so, never "no headlines".
    assert "AAPL" in _ok(e2e_client, "/api/day", day="2026-11-05")["no_headlines"]


def test_headlines_of_a_symbol_sold_out_on_the_day_or_with_no_bar_of_it(
    e2e_client: TestClient,
) -> None:
    cache = _state(e2e_client).news._cache
    broker = account(e2e_client, "Broker")
    for kind, day in (("buy", "2026-11-02"), ("sell", "2026-12-01")):
        add(e2e_client, broker, kind, day, symbol="AAPL", units=1, price=100)
    # The bars end on 20/11/2026: 1/12/2026 is a session with no bar here.
    asked = _ok(e2e_client, "/api/day", day="2026-12-01")
    assert asked["no_headlines"] == ["AAPL"]
    late = [Headline(9, int(_at("2026-12-01T15:00")), "Late", "benzinga", "https://x/9", ("AAPL",))]
    cache.store(["AAPL"], int(_at("2026-11-25T00:00")), int(_at("2026-12-05T00:00")), late)
    got = _ok(e2e_client, "/api/day", day="2026-12-01")
    assert ([h["id"] for h in got["headlines"]], got["no_headlines"]) == ([9], [])
    # The day after it is neither held nor traded, and a Saturday has no session to read.
    for day in ("2026-12-02", "2026-11-28"):
        other = _ok(e2e_client, "/api/day", day=day)
        assert (other["headlines"], other["no_headlines"]) == ([], [])


def test_a_paper_fill_on_a_daily_bar_is_of_its_date_and_an_intraday_one_of_new_yorks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fill(seq: int, interval: str, bar: int) -> JournalRow:
        return JournalRow(seq=seq, kind="fill", action="entry", symbol="AAPL", side=1, units=1,
                          price=10.0, interval=interval, bar_time=bar)  # fmt: skip

    rows = [
        fill(1, "1D", date_to_ts(date(2026, 11, 19))),
        fill(2, "5m", int(_at("2026-11-20T00:30"))),  # 19:30 of the 19th in New York
        fill(3, "1D", date_to_ts(date(2026, 11, 20))),
    ]

    desk = SimpleNamespace(
        journal=SimpleNamespace(rows={"p1": rows}.__getitem__),
        store=SimpleNamespace(get={"p1": (1, {"name": "Paper"}, "")}.get),
    )

    def accounts(_: object) -> list[str]:
        return ["p1"]

    def new_york(moment: float, _: str | None) -> date:
        return datetime.fromtimestamp(moment - 5 * 3600, UTC).date()

    monkeypatch.setattr(day_api, "_accounts", accounts)
    (got,) = day_api._traded(cast("Any", desk), date(2026, 11, 19), new_york)  # pyright: ignore[reportPrivateUsage]
    assert (got.name, [f.seq for f in got.fills]) == ("Paper", [1, 2])


def test_no_claude_tool_reads_a_day_it_carries_the_ledger() -> None:
    """CLAUDE.md §10 (ADR 0190)."""
    endpoints = {*catalog.ALLOWED, *(t.endpoint for t in catalog.PORTFOLIO.values())}
    assert "GET /settings" in endpoints  # as they are written
    assert not {"GET /day", "GET /ledger/day"} & endpoints
