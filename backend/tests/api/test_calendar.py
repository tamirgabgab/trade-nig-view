"""``GET /api/calendar`` (LP1): the market's days off and the Bank of Israel's decisions, every
watchlist's symbols' dividends, splits and earnings (offline: the committed fixtures), the user's
earnings date in place of Yahoo's, the filters, and the window's checks."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def _get(client: TestClient, **params: str) -> dict[str, Any]:
    r = client.get("/api/calendar", params=params)
    assert r.status_code == 200, r.text
    return dict(r.json())


def _rows(found: dict[str, Any]) -> list[tuple[Any, ...]]:
    return [(e["date"], e["kind"], e["symbol"], e["source"]) for e in found["events"]]


def test_a_month_of_the_watchlists_symbols_and_the_market(client: TestClient) -> None:
    found = _get(client, start="2026-11-01", end="2026-11-30")
    assert _rows(found) == [
        ("2026-11-10", "dividend", "AAA", "alpaca"),
        ("2026-11-12", "dividend", "BBB", "alpaca"),
        ("2026-11-23", "boi_rate", None, "boi"),
        ("2026-11-26", "holiday", None, "nyse"),
        ("2026-11-27", "early_close", None, "nyse"),
    ]
    dividend, *_, early = found["events"]
    assert dividend["amount"] == 0.26
    assert dividend["pay_date"] == "2026-11-13"
    assert early["time"] == "13:00"
    assert found["pending"] == []


def test_the_symbols_and_kinds_filter(client: TestClient) -> None:
    found = client.get(
        "/api/calendar",
        params=[("start", "2026-01-01"), ("end", "2027-12-31"), ("symbols", "AAA"),
                ("kinds", "split"), ("kinds", "earnings")],
    ).json()  # fmt: skip
    assert _rows(found) == [
        ("2026-06-08", "split", "AAA", "alpaca"),
        ("2026-10-29", "earnings", "AAA", "yahoo"),
        ("2027-01-28", "earnings", "AAA", "yahoo"),
    ]
    coming = found["events"][-1]
    assert coming["estimated"] is True
    assert coming["unofficial"] is True
    assert coming["when"] == "after_close"


def test_no_symbols_only_the_market(client: TestClient) -> None:
    found = _get(client, start="2026-11-01", end="2026-11-30", symbols="")
    assert {e["symbol"] for e in found["events"]} == {None}


def test_the_nyses_days_off_only_beside_its_symbols(client: TestClient) -> None:
    found = _get(client, start="2026-11-01", end="2026-11-30", symbols="AAA")  # not the NYSE's
    assert {e["kind"] for e in found["events"]} == {"dividend", "boi_rate"}


def test_the_users_earnings_date_wins_its_quarter(client: TestClient) -> None:
    r = client.put("/api/earnings/AAA", json={"date": "2027-02-02", "when": "before_open"})
    assert r.status_code == 200, r.text
    found = _get(client, start="2027-01-01", end="2027-03-31", symbols="AAA", kinds="earnings")
    assert _rows(found) == [("2027-02-02", "earnings", "AAA", "user")]
    assert found["events"][0]["unofficial"] is False


def test_a_bad_window_is_a_422(client: TestClient) -> None:
    assert (
        client.get("/api/calendar", params={"start": "2026-12-01", "end": "2026-11-01"}).status_code
        == 422
    )
    assert (
        client.get("/api/calendar", params={"start": "1900-01-01", "end": "2026-11-01"}).status_code
        == 422
    )
    assert client.get("/api/calendar", params={"start": "2026-01-01", "end": "2026-01-02",
                                               "kinds": "rain"}).status_code == 422  # fmt: skip


def test_the_month_as_an_ics_file_to_download(client: TestClient) -> None:
    """SA1: the same events, each a VEVENT titled with its ticker, downloaded as a file."""
    r = client.get("/api/calendar.ics", params={"start": "2026-11-01", "end": "2026-11-30"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/calendar")
    assert "attachment" in r.headers["content-disposition"]
    lines = r.text.replace("\r\n ", "").split("\r\n")
    assert lines.count("BEGIN:VEVENT") == 5
    assert "SUMMARY:AAA dividend" in lines
    assert "DESCRIPTION:$0.26 a share\\, paid 2026-11-13\\, source: alpaca" in lines
    assert "DTSTART:20261127T180000Z" in lines  # the early close at 13:00 New York
    assert "DTEND:20261127T183000Z" in lines  # 30 minutes, Settings > Dates & time's (DEF12)
    june = client.get("/api/calendar.ics", params={"start": "2026-06-01", "end": "2026-06-30",
                                                   "kinds": "split"})  # fmt: skip
    assert any(line.startswith("DESCRIPTION:") and "-for-" in line
               for line in june.text.replace("\r\n ", "").split("\r\n"))  # fmt: skip
    only = client.get(
        "/api/calendar.ics",
        params={"start": "2026-11-01", "end": "2026-11-30", "kinds": "boi_rate"},
    )
    assert only.text.count("BEGIN:VEVENT") == 1
    got = client.get("/api/settings").json()
    got["settings"]["dates"]["ics_event_min"] = 60
    put = {"revision": got["revision"], "settings": got["settings"]}
    assert client.put("/api/settings", json=put).status_code == 200
    longer = client.get("/api/calendar.ics", params={"start": "2026-11-01", "end": "2026-11-30"})
    assert "DTEND:20261127T190000Z" in longer.text.split("\r\n")


def test_the_half_years_tax_dates_are_the_same_for_everyone(client: TestClient) -> None:
    """RM3: 31 January and 31 July, with an empty ledger and with no symbol; a whole day in the
    file. Claude's calendar tool reads this answer, so nothing in it may come from the ledger."""
    params = {"start": "2026-07-31", "end": "2027-01-31", "kinds": "tax_date"}
    found = client.get("/api/calendar", params=params).json()["events"]
    assert [(e["date"], e["source"], e["symbol"]) for e in found] == [
        ("2026-07-31", "law", None),
        ("2027-01-31", "law", None),
    ]
    file = client.get("/api/calendar.ics", params=params).text
    assert "DTSTART;VALUE=DATE:20270131" in file
    params = {"start": "2027-01-01", "end": "2027-01-31", "symbols": ""}
    kinds = [e["kind"] for e in client.get("/api/calendar", params=params).json()["events"]]
    assert "tax_date" in kinds


def test_both_exchanges_days_off_and_the_releases_of_a_month(client: TestClient) -> None:
    """DH3: a kind may come twice on a day; the days off follow the symbols' exchange."""
    found = _get(client, start="2027-01-25", end="2027-04-30")
    rows = _rows(found)
    assert ("2027-03-23", "holiday", None, "tase") in rows  # Purim
    assert ("2027-03-26", "holiday", None, "nyse") in rows  # Good Friday
    january = [e for e in found["events"] if e["date"] == "2027-01-28" and e["symbol"] is None]
    assert [(e["title"], e["time"], e["source"], e["read_on"]) for e in january] == [
        ("US GDP", "08:30", "bea", "2026-12-29"),
        ("US PCE inflation", "08:30", "bea", "2026-12-29"),
    ]
    assert found["known"]["us_macro"] == {"start": "2027-01-01", "end": "2027-12-31"}
    assert set(found["known"]) == {"holiday", "boi_rate", "us_macro"}
    only = _get(client, start="2027-01-25", end="2027-04-30", kinds="us_macro")
    assert {e["kind"] for e in only["events"]} == {"us_macro"}
    assert set(only["known"]) == {"us_macro"}


def test_tel_avivs_and_the_releases_in_the_ics_file(client: TestClient) -> None:
    params = {"start": "2027-01-25", "end": "2027-10-20"}
    lines = client.get("/api/calendar.ics", params=params).text.replace("\r\n ", "").split("\r\n")
    ids = [x for x in lines if x.startswith("UID:")]
    assert len(ids) == len(set(ids))  # GDP and PCE share a day
    assert "SUMMARY:Tel Aviv: Purim" in lines
    assert "DTSTART:20270127T190000Z" in lines  # the Fed at 14:00 in winter New York
    assert "DTSTART:20270728T180000Z" in lines  # and in summer
    assert "DTSTART:20271018T111500Z" in lines  # Tel Aviv's early close at 14:15
    assert "UID:20270326-holiday-market@chartlab" in lines  # as it was before
