"""``/api/markets`` (G5, ADR 0084) on the e2e universe: SPX (with SPY) and TA35 as the index
tiles, two US sectors and the Tel Aviv group. The overview's numbers are the ones ``/sectors``
serves, by the same functions, and the day's are checked against the CSV files."""

from __future__ import annotations

import csv
import shutil
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.analysis.sectors import months_back
from app.api.markets import volume_ratio
from app.data.cache.news_cache import NewsCache
from app.data.news import Headline
from app.errors import DataUnavailableError
from app.macro.derived import decisions, yearly_change
from app.macro.fixtures import read_macro_fixture
from app.macro.series import MacroSeries
from app.macro.service import MacroService
from app.main import create_app
from app.models.bars import date_to_ts
from tests.api.conftest import E2E_DATA
from tests.conftest import FIXTURES_DIR as FIXTURES
from tests.conftest import IsolatedSettings

Row = dict[str, Any]
LAST = date(2026, 11, 20)


def rows(stem: str) -> list[dict[str, str]]:
    with (E2E_DATA / "daily" / f"{stem}.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def member(body: Row, symbol: str) -> Row:
    return next(m for g in body["groups"] for m in g["members"] if m["symbol"] == symbol)


def market(body: Row, name: str) -> Row:
    return next(m for m in body["markets"] if m["name"] == name)


@pytest.fixture
def overview(e2e_client: TestClient) -> Row:
    body: Row = e2e_client.get("/api/markets/overview").json()
    return body


def test_the_tiles_are_the_indexes_the_universe_has_each_with_its_etf(overview: Row) -> None:
    tiles = overview["indexes"]
    # The coin first (E5; ETH and SOL absent), then the indexes (NDX, DJI, VIX, TA125 absent).
    assert [t["symbol"] for t in tiles] == ["BTC-USD", "^GSPC", "TA35.TA"]
    btc, spx, ta35 = tiles
    assert btc["proxy"] is None  # priced live itself
    assert spx["proxy"]["symbol"] == "SPY"
    assert ta35["proxy"] is None
    closes = [float(r["close"]) for r in rows("_GSPC")]
    assert spx["time"] == LAST.isoformat()
    assert (spx["last"], spx["previous"]) == (closes[-1], closes[-2])
    assert spx["change"] == pytest.approx(closes[-1] / closes[-2] - 1, rel=1e-12)
    assert spx["spark"] == closes[-20:]
    spy = [float(r["close"]) for r in rows("SPY")]
    assert spx["proxy"]["change"] == pytest.approx(spy[-1] / spy[-2] - 1, rel=1e-12)


def test_the_returns_are_those_of_the_sectors_page(e2e_client: TestClient, overview: Row) -> None:
    theirs = e2e_client.get("/api/sectors/returns", params={"basis": "total"}).json()
    assert overview["periods"] == theirs["periods"]
    for group, other in zip(overview["groups"], theirs["groups"], strict=True):
        assert group["name"] == other["name"]
        assert group["benchmark"]["returns"] == other["benchmark"]["returns"]
        assert [m["returns"] for m in group["members"]] == [m["returns"] for m in other["members"]]
    assert [g["market"] for g in overview["groups"]] == ["US", "US", "Tel Aviv"]


def test_a_stock_has_its_day_and_its_volume_against_the_sessions_before(overview: Row) -> None:
    msft = member(overview, "MSFT")
    data = rows("MSFT")
    closes = [float(r["close"]) for r in data]
    volumes = np.array([float(r["volume"]) for r in data])
    assert msft["change"] == pytest.approx(closes[-1] / closes[-2] - 1, rel=1e-12)
    assert msft["volume_ratio"] == pytest.approx(volumes[-1] / volumes[-21:-1].mean(), rel=1e-12)
    assert msft["sector"] == "Information Technology"
    assert msft["spark"] == closes[-20:]  # as an index tile's (FL1, ADR 0245)


def test_each_market_has_the_breadth_of_the_sectors_page(
    e2e_client: TestClient, overview: Row
) -> None:
    breadth = e2e_client.get("/api/sectors/breadth").json()  # every US stock of the sectors
    us = market(overview, "US")
    assert (us["above50"], us["above200"]) == (breadth["above50"][-1], breadth["above200"][-1])
    assert us["day"] == LAST.isoformat()
    assert market(overview, "Tel Aviv")["above50"] is not None


def edited(tmp_path: Path, stem: str, edit: Callable[[list[str]], list[str]]) -> TestClient:
    """A client of the e2e universe with the lines of one daily file edited."""
    fixtures = tmp_path / "fixtures"
    shutil.copytree(E2E_DATA / "daily", fixtures / "daily")
    shutil.copytree(E2E_DATA / "macro", fixtures / "macro")
    path = fixtures / "daily" / f"{stem}.csv"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(edit(lines)), encoding="utf-8")
    return TestClient(
        create_app(
            IsolatedSettings(
                offline=True,
                chartlab_data_dir=tmp_path / "data",
                universe_file=E2E_DATA / "universe.toml",
                fixtures_dir=fixtures,
            )
        )
    )


def test_a_stock_behind_its_market_keeps_its_own_last_bar(tmp_path: Path) -> None:
    with edited(tmp_path, "JPM", lambda lines: lines[:-1]) as client:
        body = client.get("/api/markets/overview").json()
    assert member(body, "JPM")["time"] == "2026-11-19"
    assert market(body, "US")["day"] == LAST.isoformat()


def test_a_stock_without_bars_has_no_line(tmp_path: Path) -> None:
    with edited(tmp_path, "JPM", lambda lines: lines[:1]) as client:
        jpm = member(client.get("/api/markets/overview").json(), "JPM")
    assert (jpm["last"], jpm["spark"]) == (None, [])


def test_one_stock_ahead_is_not_its_markets_day(tmp_path: Path) -> None:
    # A stray bar of AAPL alone (a holiday, or the first stock the queue refreshed): the market's
    # day is the one at least half its stocks traded, and so is the news's.
    def ahead(lines: list[str]) -> list[str]:
        return [*lines, lines[-1].replace("2026-11-20", "2026-11-23", 1)]

    with edited(tmp_path, "AAPL", ahead) as client:
        body = client.get("/api/markets/overview").json()
    assert member(body, "AAPL")["time"] == "2026-11-23"
    assert market(body, "US")["day"] == LAST.isoformat()
    assert body["news"]["day"] == LAST.isoformat()


def headline(when: datetime, k: int) -> Headline:
    t = int(when.timestamp()) + k
    return Headline(t, t, f"Note {k}", "test", f"https://example.com/{t}", ("AAPL",))


def test_the_news_is_the_last_session_by_the_news_indicators_rule(
    e2e_client: TestClient, tmp_path: Path
) -> None:
    # One headline a weekday since June (the usual needs 60 sessions), then nine on the last
    # session: unusual for AAPL.
    days = range(date_to_ts(date(2026, 6, 1)), date_to_ts(LAST), 86_400)
    found = [
        headline(datetime.fromtimestamp(d, UTC).replace(hour=15), 0)
        for d in days
        if datetime.fromtimestamp(d, UTC).weekday() < 5
    ]
    found += [headline(datetime(2026, 11, 20, 15, tzinfo=UTC), k) for k in range(9)]
    NewsCache(tmp_path / "data" / "bars.db").store(
        ["AAPL"], date_to_ts(date(2026, 6, 1)), date_to_ts(date(2026, 11, 21)), found
    )
    news = e2e_client.get("/api/markets/overview").json()["news"]
    assert (news["day"], news["covered"], news["headlines"]) == (LAST.isoformat(), 1, 9)
    assert not news["offered"]  # offline: no provider, the cached headlines still count
    (top,) = news["top"]
    assert (top["symbol"], top["count"], top["unusual"]) == ("AAPL", 9, True)
    assert top["ratio"] == pytest.approx(9.0, rel=0.2)


def test_no_headlines_downloaded_is_none_covered_not_zero(overview: Row) -> None:
    assert overview["news"] == {
        "offered": False,
        "day": LAST.isoformat(),
        "covered": 0,
        "headlines": 0,
        "top": [],
    }


# ---------------------------------------------------------------- macro


def test_the_macro_values_each_with_the_one_before(e2e_client: TestClient) -> None:
    body = {v["id"]: v for v in e2e_client.get("/api/markets/macro").json()}
    assert list(body) == ["boi_rate", "inflation", "usd_ils_boi"]
    with (E2E_DATA / "macro" / "usd_ils_boi.csv").open(encoding="utf-8") as handle:
        usd = list(csv.DictReader(handle))
    dollar = body["usd_ils_boi"]
    assert (dollar["time"], dollar["value"]) == (usd[-1]["date"], float(usd[-1]["value"]))
    assert (dollar["previous_time"], dollar["previous"]) == (
        usd[-2]["date"],
        float(usd[-2]["value"]),
    )
    with (E2E_DATA / "macro" / "cpi.csv").open(encoding="utf-8") as handle:
        cpi = {r["date"]: float(r["value"]) for r in csv.DictReader(handle)}
    inflation = body["inflation"]
    assert inflation["time"] == "2026-08-01"
    assert inflation["value"] == pytest.approx(100 * (cpi["2026-08-01"] / cpi["2025-08-01"] - 1))
    assert inflation["previous"] == pytest.approx(100 * (cpi["2026-07-01"] / cpi["2025-07-01"] - 1))
    assert inflation["unit"] == "%"
    # The rate repeats daily: its date is the decision's, the value before the rate before it.
    rate = body["boi_rate"]
    assert (rate["time"], rate["value"]) == ("2015-01-01", 0.25)
    assert (rate["previous_time"], rate["previous"]) == ("2005-01-01", 4.0)
    assert all(v["error"] is None for v in body.values())


def test_one_series_that_cannot_be_had_leaves_the_others(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = MacroService.get

    def get(self: MacroService, series: str) -> Any:
        if series == "cpi":
            raise DataUnavailableError("No data for macro series cpi: boi: down")
        return real(self, series)

    monkeypatch.setattr(MacroService, "get", get)
    body = {v["id"]: v for v in e2e_client.get("/api/markets/macro").json()}
    assert body["inflation"]["error"] == "No data for macro series cpi: boi: down"
    assert body["inflation"]["value"] is None
    assert body["boi_rate"]["error"] is None
    assert body["usd_ils_boi"]["value"] is not None


def day(iso: str) -> int:
    return (date.fromisoformat(iso) - date(1970, 1, 1)).days


def test_the_yearly_change_matches_the_month_a_year_back_by_date() -> None:
    series = MacroSeries.from_pairs(
        {day("2025-01-01"): 100.0, day("2025-03-01"): 101.0, day("2026-01-01"): 103.0}
        | {day("2026-02-01"): 104.0, day("2026-03-01"): 102.01}
    )
    out = yearly_change(series)
    # February 2025 is missing: February 2026 has no yearly change, the others do.
    assert [date(1970, 1, 1).toordinal() + int(d) for d in out.days] == [
        date(2026, 1, 1).toordinal(),
        date(2026, 3, 1).toordinal(),
    ]
    assert out.values.tolist() == pytest.approx([3.0, 1.0])


def test_a_decided_rate_is_its_decisions() -> None:
    series = MacroSeries.from_pairs({1: 3.0, 2: 3.0, 3: 3.25, 4: 3.25, 5: 3.25, 6: 3.0})
    out = decisions(series)
    assert (out.days.tolist(), out.values.tolist()) == ([1, 3, 6], [3.0, 3.25, 3.0])
    assert len(decisions(MacroSeries.from_pairs({}))) == 0


def test_the_volume_ratio_needs_the_window_and_a_volume_before() -> None:
    assert volume_ratio(np.array([1.0] * 20 + [3.0])) == pytest.approx(3.0)
    assert volume_ratio(np.array([1.0] * 20)) is None
    assert volume_ratio(np.array([0.0] * 20 + [5.0])) is None


#: The committed Bank of Israel snapshots (``scripts/make_macro_fixtures.py``).
SNAPSHOTS = Path(__file__).resolve().parents[2] / "fixtures"


@pytest.fixture
def snapshots(tmp_path: Path) -> Iterator[TestClient]:
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=FIXTURES / "universe.toml",
        fixtures_dir=SNAPSHOTS,
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def test_the_macro_history_from_the_offline_snapshots(snapshots: TestClient) -> None:
    """The real Bank of Israel snapshots: every series from 1994, the real rate on the known
    CPI, a step series held from the range's first day."""
    client = snapshots
    body = client.get("/api/markets/macro/history").json()
    assert [s["id"] for s in body] == [
        "boi_rate", "real_rate", "inflation", "cpi_monthly", "usd_ils_boi",
        "mortgage_fixed_cpi", "mortgage_fixed_unlinked",
    ]  # fmt: skip
    series = {s["id"]: s for s in body}
    assert all(s["error"] is None and s["points"][0]["date"] >= "1994-01-01" for s in body)
    # The rate's snapshot starts on 1994-01-27.
    assert series["boi_rate"]["points"][0]["date"] == "1994-01-27"
    # The last real rate: the last rate deflated by October 2026's 12-month change, known from
    # 2026-11-16 (the rate snapshot runs to 2026-11-26).
    cpi = read_macro_fixture(SNAPSHOTS / "macro" / "cpi.csv")
    by_month = {
        str(np.datetime64(int(d), "D")): v for d, v in zip(cpi.days, cpi.values, strict=True)
    }
    october = 100 * (by_month["2026-10-01"] / by_month["2025-10-01"] - 1)
    last = series["real_rate"]["points"][-1]
    assert last["date"] == "2026-11-16"
    assert last["value"] == pytest.approx(100 * (1.0325 / (1 + october / 100) - 1), abs=1e-6)
    assert series["inflation"]["points"][-1] == {"date": "2026-10-01", "value": round(october, 6)}


def test_the_macro_history_range(snapshots: TestClient) -> None:
    client = snapshots
    one = client.get("/api/markets/macro/history", params={"years": 1}).json()
    rate = next(s for s in one if s["id"] == "boi_rate")["points"]
    # A step series starts with the rate in effect on the range's first day, a year back.
    first = months_back(datetime.now(UTC).date(), 12)
    snapshot = read_macro_fixture(SNAPSHOTS / "macro" / "boi_rate.csv")
    held = snapshot.values[
        np.searchsorted(snapshot.days, (first - date(1970, 1, 1)).days, side="right") - 1
    ]
    assert rate[0] == {"date": first.isoformat(), "value": float(held)}
    assert client.get("/api/markets/macro/history", params={"years": 0}).status_code == 422
