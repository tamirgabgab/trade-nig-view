"""``/api/sectors`` (E2, ADR 0067) on the e2e universe: two sectors (XLK over AAPL, NVDA and
MSFT; XLF over JPM), the Tel Aviv group (TA35 and TEVA.TA, on Tel Aviv's days, in shekels), SPY
as the market. The numbers are checked against the CSV files."""

from __future__ import annotations

import csv
import shutil
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any, get_args

import pytest
from fastapi.testclient import TestClient

from app.api.sectors import MARKET, RATES, groups
from app.config import REPO_ROOT
from app.data.universe import Universe
from app.main import create_app
from app.models.symbols import Sector
from tests.api.conftest import E2E_DATA
from tests.api.test_backfill import TODAY, online, wait_for
from tests.conftest import IsolatedSettings

__all__ = ["online"]  # the fixture: the app with a working queue, on fake providers

Row = dict[str, Any]


def closes(stem: str, column: str = "close") -> dict[date, float]:
    with (E2E_DATA / "daily" / f"{stem}.csv").open(newline="", encoding="utf-8") as handle:
        return {date.fromisoformat(r["date"]): float(r[column]) for r in csv.DictReader(handle)}


def back(prices: dict[date, float], anchor: date) -> float:
    """The last close at or before ``anchor``."""
    return prices[max(d for d in prices if d <= anchor)]


LAST = date(2026, 11, 20)  # every e2e series ends on this Friday


def group(body: Row, name: str) -> Row:
    return next(g for g in body["groups"] if g["name"] == name)


def member(body: Row, name: str, symbol: str) -> Row:
    return next(m for m in group(body, name)["members"] if m["symbol"] == symbol)


# ---------------------------------------------------------------- the groups


def test_the_groups_come_from_the_universe(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/returns").json()
    assert [g["name"] for g in body["groups"]] == [
        "Information Technology",
        "Financials",
        "Tel Aviv 35",
    ]
    tech = group(body, "Information Technology")
    assert tech["benchmark"]["symbol"] == "XLK"
    assert [m["symbol"] for m in tech["members"]] == ["AAPL", "NVDA", "MSFT"]
    assert not tech["price_only"]
    # A Tel Aviv share has a GICS sector too, and still belongs with the Tel Aviv index.
    tel_aviv = group(body, "Tel Aviv 35")
    assert tel_aviv["benchmark"]["symbol"] == "TA35.TA"
    assert [m["symbol"] for m in tel_aviv["members"]] == ["TEVA.TA"]
    assert tel_aviv["price_only"]  # an index pays no dividends
    assert body["market"]["symbol"] == "SPY"
    assert body["periods"] == ["1W", "1M", "3M", "YTD", "1Y", "3Y"]
    assert (body["basis"], body["window"]) == ("total", 63)
    assert (body["missing"], body["failed"]) == ([], [])


def test_the_real_universe_gives_eleven_sectors_and_tel_aviv() -> None:
    """What the user opens first: ``backend/config/universe.toml`` itself (no bars needed)."""
    universe = Universe.load(REPO_ROOT / "backend" / "config" / "universe.toml")
    found = {g.name: g for g in groups(universe)}
    assert list(found) == [*get_args(Sector), "Tel Aviv 35"]
    for sector in get_args(Sector):
        group = found[sector]
        assert group.benchmark is not None
        assert (group.benchmark.type, group.benchmark.currency) == ("etf", "USD"), sector
        assert len(group.members) == 5, sector
        assert {(m.type, m.currency, m.sector) for m in group.members} == {("stock", "USD", sector)}
    tel_aviv = found["Tel Aviv 35"]
    assert tel_aviv.benchmark is not None
    assert (tel_aviv.benchmark.symbol, tel_aviv.benchmark.type) == ("TA35.TA", "index")
    assert len(tel_aviv.members) == 12
    assert {m.currency for m in tel_aviv.members} == {"ILS"}
    # The market and the rate the conversion to dollars reads are there by these names.
    market, rate = universe.resolve(MARKET), universe.resolve(RATES["ILS"])
    assert market is not None
    assert market.currency == "USD"
    assert rate is not None
    assert rate.currency == "ILS"
    # Every US stock of the sectors: the default breadth group.
    assert sum(len(found[s].members) for s in get_args(Sector)) == 55


# ---------------------------------------------------------------- returns


def test_returns_are_from_the_last_close_at_or_before_each_anchor(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/returns", params={"basis": "price"}).json()
    xlk = group(body, "Information Technology")["benchmark"]
    prices = closes("XLK")
    assert xlk["last"] == LAST.isoformat()
    want = {
        "1W": date(2026, 11, 13),
        "1M": date(2026, 10, 20),
        "3M": date(2026, 8, 20),
        "YTD": date(2025, 12, 31),
        "1Y": date(2025, 11, 20),
        "3Y": date(2023, 11, 20),
    }
    for period, anchor in want.items():
        expected = prices[LAST] / back(prices, anchor) - 1
        assert xlk["returns"][period] == pytest.approx(expected, rel=1e-12), period


def test_the_total_return_holds_the_dividend_and_the_price_return_does_not(
    e2e_client: TestClient,
) -> None:
    total = e2e_client.get("/api/sectors/returns").json()
    price = e2e_client.get("/api/sectors/returns", params={"basis": "price"}).json()
    name = "Information Technology"
    # XLK went ex-dividend on 2026-09-21: inside the last three months, not the last week.
    assert total["basis"] == "total"
    t, p = group(total, name)["benchmark"]["returns"], group(price, name)["benchmark"]["returns"]
    assert t["1W"] == pytest.approx(p["1W"], rel=1e-12)
    assert t["3M"] > p["3M"]
    adjusted = closes("XLK", "adj_close")
    assert t["3M"] == pytest.approx(adjusted[LAST] / back(adjusted, date(2026, 8, 20)) - 1)


def test_a_period_longer_than_the_history_is_null(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/returns").json()
    # TEVA.TA's 1,200 sessions start in April 2022: three years are there...
    teva = member(body, "Tel Aviv 35", "TEVA.TA")
    assert teva["returns"]["3Y"] is not None
    assert min(closes("TEVA.TA")) > date(2022, 1, 1)
    # ...and a symbol's row never invents one (every e2e series is long enough: none is null).
    assert all(v is not None for v in teva["returns"].values())


def test_a_member_is_set_against_its_etf_and_an_etf_against_the_market(
    e2e_client: TestClient,
) -> None:
    body = e2e_client.get("/api/sectors/returns").json()
    tech = group(body, "Information Technology")
    aapl = member(body, "Information Technology", "AAPL")
    for period in body["periods"]:
        assert aapl["relative"][period] == pytest.approx(
            aapl["returns"][period] - tech["benchmark"]["returns"][period], abs=1e-12
        )
        assert tech["benchmark"]["relative"][period] == pytest.approx(
            tech["benchmark"]["returns"][period] - body["market"]["returns"][period], abs=1e-12
        )
    assert body["market"]["relative"] is None  # the market has no reference
    assert body["market"]["trend"] is None
    assert aapl["trend"] is not None
    assert aapl["direction"] in ("up", "down", "flat")


def test_against_the_tel_aviv_index_both_sides_are_price_returns(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/returns").json()  # total returns asked
    teva = member(body, "Tel Aviv 35", "TEVA.TA")
    share, index = closes("TEVA.TA"), closes("TA35.TA")
    adjusted = closes("TEVA.TA", "adj_close")
    anchor = date(2025, 11, 20)  # TEVA.TA went ex-dividend on 2026-06-02, inside the last year
    assert teva["returns"]["1Y"] == pytest.approx(adjusted[LAST] / back(adjusted, anchor) - 1)
    price_return = share[LAST] / back(share, anchor) - 1
    assert teva["returns"]["1Y"] > price_return
    assert teva["relative"]["1Y"] == pytest.approx(
        price_return - (index[LAST] / back(index, anchor) - 1), abs=1e-12
    )
    # The index is in shekels: it is not set against SPY.
    assert group(body, "Tel Aviv 35")["benchmark"]["relative"] is None


def test_the_window_of_the_trend_is_a_parameter(e2e_client: TestClient) -> None:
    short = e2e_client.get("/api/sectors/returns", params={"window": 21}).json()
    long = e2e_client.get("/api/sectors/returns", params={"window": 126}).json()
    assert (short["window"], long["window"]) == (21, 126)
    name = "Information Technology"
    assert member(short, name, "AAPL")["trend"] != member(long, name, "AAPL")["trend"]
    assert e2e_client.get("/api/sectors/returns", params={"window": 4}).status_code == 422
    assert e2e_client.get("/api/sectors/returns", params={"basis": "net"}).status_code == 422


# ---------------------------------------------------------------- relative strength


def test_relative_strength_is_the_rebased_ratio_on_the_days_both_have(
    e2e_client: TestClient,
) -> None:
    body = e2e_client.get("/api/sectors/strength", params={"symbol": "XLK"}).json()
    assert (body["symbol"], body["benchmark"], body["basis"]) == ("XLK", "SPY", "total")
    assert (body["in_dollars"], body["window"]) == (False, 63)
    xlk, spy = closes("XLK", "adj_close"), closes("SPY", "adj_close")
    days = sorted(set(xlk) & set(spy))
    assert body["time"] == [d.isoformat() for d in days]
    base = xlk[days[0]] / spy[days[0]]
    assert body["rs"][0] == 100.0
    for i in (1, 250, len(days) - 1):
        want = 100 * (xlk[days[i]] / spy[days[i]]) / base
        assert body["rs"][i] == pytest.approx(want, rel=1e-12)
    assert body["trend"][:62] == [None] * 62
    assert body["trend"][62] is not None
    assert body["direction"] in ("up", "down", "flat")


def test_a_member_is_set_against_its_sectors_etf_by_default(e2e_client: TestClient) -> None:
    assert e2e_client.get("/api/sectors/strength?symbol=AAPL").json()["benchmark"] == "XLK"
    assert e2e_client.get("/api/sectors/strength?symbol=jpm").json()["benchmark"] == "XLF"
    assert e2e_client.get("/api/sectors/strength?symbol=XLF").json()["benchmark"] == "SPY"
    chosen = e2e_client.get("/api/sectors/strength?symbol=AAPL&benchmark=SPY").json()
    assert chosen["benchmark"] == "SPY"


def test_since_rebases_at_the_first_day_from_it_and_keeps_the_trend(
    e2e_client: TestClient,
) -> None:
    whole = e2e_client.get("/api/sectors/strength?symbol=XLK").json()
    cut = e2e_client.get("/api/sectors/strength?symbol=XLK&since=2026-01-01").json()
    assert cut["time"][0] == "2026-01-01"  # the synthetic calendar has no holidays
    assert cut["rs"][0] == 100.0
    at = whole["time"].index("2026-01-01")
    assert cut["rs"][-1] == pytest.approx(100 * whole["rs"][-1] / whole["rs"][at], rel=1e-12)
    # The trend is of the whole history: no warm-up at the first day shown, the same values.
    assert cut["trend"] == pytest.approx(whole["trend"][at:], rel=1e-9)


def test_a_tel_aviv_share_against_its_index_is_in_shekels_by_price(
    e2e_client: TestClient,
) -> None:
    body = e2e_client.get("/api/sectors/strength?symbol=TEVA.TA").json()
    assert (body["benchmark"], body["basis"], body["in_dollars"]) == ("TA35.TA", "price", False)
    share, index = closes("TEVA.TA"), closes("TA35.TA")
    days = sorted(set(share) & set(index))
    assert len(body["time"]) == len(days) == 1200  # the same calendar: Sundays included
    assert date.fromisoformat(body["time"][0]).weekday() in (6, 0, 1, 2, 3)
    want = 100 * (share[LAST] / index[LAST]) / (share[days[0]] / index[days[0]])
    assert body["rs"][-1] == pytest.approx(want, rel=1e-12)


RATE_SYMBOL = """
[[symbols]]
symbol = "ILS=X"
display = "USDILS"
name = "US Dollar / Israeli Shekel"
type = "forex"
group = "Forex"
exchange = "FX"
currency = "ILS"
has_volume = false
"""


def rate_on(day: date) -> float:
    """The test's dollar in shekels: 3.2 on 2021-01-01, a little more every day."""
    return 3.2 + 0.0004 * (day - date(2021, 1, 1)).days


def app_with(tmp_path: Path, more: str, *, rate: bool, base: str | None = None) -> TestClient:
    """The e2e universe (or ``base``, an edited copy of it) and ``more`` symbols, offline, with or
    without the rate's bars (the e2e backend itself has no rate: the Planner's tests need it
    without Yahoo's USD/ILS)."""
    fixtures = tmp_path / "fixtures"
    shutil.copytree(E2E_DATA / "daily", fixtures / "daily")
    if rate:
        with (fixtures / "daily" / "ILS_X.csv").open("w", newline="", encoding="utf-8") as handle:
            out = csv.writer(handle, lineterminator="\n")
            out.writerow(["date", "open", "high", "low", "close", "adj_close", "volume"])
            day = date(2021, 1, 1)
            while day <= LAST:
                if day.weekday() < 5:
                    r = round(rate_on(day), 6)
                    out.writerow([day.isoformat(), r, r, r, r, r, 0.0])
                day += timedelta(days=1)
    universe = tmp_path / "universe.toml"
    universe.write_text(
        (base or (E2E_DATA / "universe.toml").read_text(encoding="utf-8")) + more,
        encoding="utf-8",
    )
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=universe,
        fixtures_dir=fixtures,
    )
    return TestClient(create_app(settings))


@pytest.fixture
def with_rate(tmp_path: Path) -> Iterator[TestClient]:
    with app_with(tmp_path, RATE_SYMBOL, rate=True) as client:
        yield client


def test_a_tel_aviv_share_against_spy_is_taken_to_dollars(with_rate: TestClient) -> None:
    body = with_rate.get("/api/sectors/strength?symbol=TEVA.TA&benchmark=SPY").json()
    assert (body["basis"], body["in_dollars"]) == ("total", True)
    share, spy = closes("TEVA.TA", "adj_close"), closes("SPY", "adj_close")
    days = sorted(d for d in set(share) & set(spy) if d.weekday() < 5)
    assert body["time"] == [d.isoformat() for d in days]
    # No Sunday (New York is closed) and, until 2026, no Friday (Tel Aviv was).
    early = [d for d in days if d < date(2026, 1, 5)]
    assert {d.weekday() for d in early} == {0, 1, 2, 3}
    assert {d.weekday() for d in days if d >= date(2026, 1, 5)} == {0, 1, 2, 3, 4}

    def dollars(d: date) -> float:
        return share[d] / round(rate_on(d), 6)

    want = 100 * (dollars(LAST) / spy[LAST]) / (dollars(days[0]) / spy[days[0]])
    assert body["rs"][-1] == pytest.approx(want, rel=1e-12)
    # The shekel's own move is in it: against the share in shekels the number differs.
    shekels = 100 * (share[LAST] / spy[LAST]) / (share[days[0]] / spy[days[0]])
    assert body["rs"][-1] != pytest.approx(shekels, rel=1e-6)
    # In its own currency nothing is converted.
    own = with_rate.get("/api/sectors/strength?symbol=TEVA.TA").json()
    assert (own["benchmark"], own["in_dollars"]) == ("TA35.TA", False)


def test_two_currencies_without_a_rate_are_refused(e2e_client: TestClient) -> None:
    refused = e2e_client.get("/api/sectors/strength?symbol=TEVA.TA&benchmark=SPY")
    assert refused.status_code == 422
    assert refused.json()["code"] == "invalid_pair"
    assert "no exchange rate to the dollar" in refused.json()["detail"]


def test_a_rate_whose_bars_are_not_here_is_a_wait_not_a_refusal(tmp_path: Path) -> None:
    # The rate is in the universe and its bars are not loaded: "try again", not "no rate".
    with app_with(tmp_path, RATE_SYMBOL, rate=False) as client:
        waiting = client.get("/api/sectors/strength?symbol=TEVA.TA&benchmark=SPY")
    assert waiting.status_code == 503
    assert waiting.json()["code"] == "data_unavailable"
    assert "ILS=X" in waiting.json()["detail"]


NO_BARS = """
[[symbols]]
symbol = "GONE"
display = "GONE"
name = "A stock no provider has"
sector = "Financials"
type = "stock"
group = "Financials"
exchange = "NYSE"
"""


def test_a_symbol_that_cannot_be_loaded_is_failed_not_downloading(tmp_path: Path) -> None:
    with app_with(tmp_path, NO_BARS, rate=False) as client:
        body = client.get("/api/sectors/returns").json()
        strength = client.get("/api/sectors/strength?symbol=GONE")
    # "missing" makes the page ask again every few seconds: only what is really on its way.
    assert (body["missing"], body["failed"]) == ([], ["GONE"])
    gone = member(body, "Financials", "GONE")
    assert (gone["last"], gone["relative"], gone["trend"]) == (None, None, None)
    assert set(gone["returns"].values()) == {None}
    assert strength.status_code == 503
    assert "No daily bars of GONE could be loaded" in strength.json()["detail"]


def test_pairs_that_cannot_be_compared_are_refused(e2e_client: TestClient) -> None:
    same = e2e_client.get("/api/sectors/strength?symbol=SPY&benchmark=spy")
    assert same.status_code == 422
    assert same.json()["code"] == "invalid_pair"
    assert e2e_client.get("/api/sectors/strength?symbol=NOPE").status_code == 404
    assert e2e_client.get("/api/sectors/strength?symbol=XLK&benchmark=NOPE").status_code == 404
    assert e2e_client.get("/api/sectors/strength?symbol=XLK&window=4").status_code == 422
    # An index against anything is a price comparison.
    index = e2e_client.get("/api/sectors/strength?symbol=XLK&benchmark=^GSPC").json()
    assert index["basis"] == "price"
    late = e2e_client.get("/api/sectors/strength?symbol=XLK&since=2030-01-01").json()
    assert (late["time"], late["rs"], late["direction"]) == ([], [], None)


# ---------------------------------------------------------------- with the queue


def test_with_the_queue_nothing_downloads_here_and_missing_symbols_are_named(
    online: TestClient,
) -> None:
    """The app with providers (E1): the views read the cache; a symbol the queue has not
    downloaded yet is listed, and a strength of it says to try again."""

    def all_daily(body: Row) -> bool:
        return all(r["daily"] is not None for r in body["rows"])

    first = online.get("/api/sectors/returns").json()
    assert set(first["missing"]) <= {
        r["symbol"] for r in online.get("/api/backfill").json()["rows"]
    }
    wait_for(all_daily, online, "/api/backfill")
    body = online.get("/api/sectors/returns").json()
    assert body["missing"] == []
    # The fake provider serves two daily bars: a week back there is none, so no return.
    assert group(body, "Financials")["benchmark"]["returns"]["1W"] is None
    assert (
        group(body, "Financials")["benchmark"]["last"]
        == (TODAY - timedelta(days=1)).isoformat()  # the fake bars: no race at midnight
    )
