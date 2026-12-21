"""``/api/sectors`` correlation, rotation and breadth (E3, ADR 0068) on the e2e universe. The
numbers are computed again here from the CSV files, by hand or with the golden models."""

from __future__ import annotations

import math
import shutil
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.api.conftest import E2E_DATA
from tests.api.test_sectors import LAST, RATE_SYMBOL, Row, app_with, closes, rate_on
from tests.conftest import IsolatedSettings
from tests.golden.lk5_models import golden_normalized
from tests.golden.sector_models import (
    golden_advance_decline,
    golden_breadth_above,
    golden_correlation,
    golden_log_returns,
    golden_rolling_correlation,
    golden_rotation,
)

SECTOR_SET = ["SPY", "XLK", "XLF"]
"""The market and the e2e universe's two sector ETFs (the same calendar)."""


def newest(stem: str, column: str, tail: int) -> dict[date, float]:
    """The newest ``tail`` bars of a series, by date."""
    return dict(sorted(closes(stem, column).items())[-tail:])


def aligned(
    stems: list[str], column: str = "adj_close", tail: int = 1200
) -> tuple[list[date], list[list[float]]]:
    """The newest ``tail`` bars of each series, on the days all of them have: (days, a list of
    prices per series)."""
    series = [newest(s, column, tail) for s in stems]
    days = sorted(d for d in series[0] if all(d in other for other in series[1:]))
    return days, [[s[d] for d in days] for s in series]


# ---------------------------------------------------------------- correlation


def test_the_matrix_of_the_sector_etfs_and_the_market(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/correlation").json()
    assert [s["symbol"] for s in body["symbols"]] == SECTOR_SET
    assert (body["window"], body["basis"]) == (63, "total")
    assert (body["asynchronous"], body["survivorship"], body["pair"]) == (False, False, None)
    days, prices = aligned(SECTOR_SET)
    assert (body["days"], body["as_of"]) == (len(days), LAST.isoformat())
    want = golden_correlation([golden_log_returns(p) for p in prices], 63)
    for row, expected in zip(body["matrix"], want, strict=True):
        assert row == pytest.approx(expected, rel=1e-9, abs=1e-12)
    assert [body["matrix"][i][i] for i in range(3)] == pytest.approx([1.0, 1.0, 1.0])


def test_a_group_is_its_benchmark_and_members_and_says_survivorship(
    e2e_client: TestClient,
) -> None:
    body = e2e_client.get(
        "/api/sectors/correlation",
        params={"group": "Information Technology", "window": 21, "basis": "price"},
    ).json()
    names = ["XLK", "AAPL", "NVDA", "MSFT"]
    assert [s["symbol"] for s in body["symbols"]] == names
    assert (body["survivorship"], body["asynchronous"]) == (True, False)
    _, prices = aligned(names, "close")
    want = golden_correlation([golden_log_returns(p) for p in prices], 21)
    assert body["matrix"][1] == pytest.approx(want[1], rel=1e-9, abs=1e-12)
    unknown = e2e_client.get("/api/sectors/correlation", params={"group": "Nope"})
    assert (unknown.status_code, unknown.json()["code"]) == (404, "unknown_group")


def test_tel_aviv_can_join_the_sectors_and_the_answer_says_the_closes_differ(
    e2e_client: TestClient,
) -> None:
    body = e2e_client.get("/api/sectors/correlation", params={"tel_aviv": True}).json()
    assert [s["symbol"] for s in body["symbols"]] == [*SECTOR_SET, "TA35.TA"]
    assert body["asynchronous"]
    # Fewer days: the days Tel Aviv and New York both traded.
    assert body["basis"] == "price"  # an index is in the set: price returns for every series
    days, prices = aligned([*SECTOR_SET, "TA35.TA"], "close")
    assert body["days"] == len(days) < 1200
    want = golden_correlation([golden_log_returns(p) for p in prices], 63)
    assert body["matrix"][3] == pytest.approx(want[3], rel=1e-9, abs=1e-12)
    # Inside its own group Tel Aviv is on one calendar.
    own = e2e_client.get("/api/sectors/correlation", params={"group": "Tel Aviv 35"}).json()
    assert [s["symbol"] for s in own["symbols"]] == ["TA35.TA", "TEVA.TA"]
    assert not own["asynchronous"]
    assert own["days"] == 1200


def test_a_pairs_rolling_correlation_ends_at_the_matrix(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/correlation", params={"a": "xlk", "b": "SPY"}).json()
    pair = body["pair"]
    days, prices = aligned(SECTOR_SET)
    assert (pair["a"], pair["b"]) == ("XLK", "SPY")
    assert pair["time"] == [d.isoformat() for d in days]
    returns = [golden_log_returns(p) for p in prices]
    want = golden_rolling_correlation(returns[1], returns[0], 63)
    assert pair["rho"][:63] == [None] * 63  # the first return is on the second day
    assert pair["rho"][63:] == pytest.approx(want[63:], rel=1e-9, abs=1e-12)
    assert pair["rho"][-1] == pytest.approx(body["matrix"][1][0], rel=1e-9)
    for bad in ({"a": "XLK", "b": "XLK"}, {"a": "XLK", "b": "AAPL"}):
        refused = e2e_client.get("/api/sectors/correlation", params=bad)
        assert (refused.status_code, refused.json()["code"]) == (422, "invalid_pair")
    assert e2e_client.get("/api/sectors/correlation", params={"window": 4}).status_code == 422


# ---------------------------------------------------------------- rotation


def point(body: Row, symbol: str) -> Row:
    return next(p for p in body["points"] if p["symbol"] == symbol)


def test_the_sector_etfs_rotate_around_the_market(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/rotation").json()
    assert (body["benchmark"]["symbol"], body["basis"]) == ("SPY", "total")
    assert (body["strength"], body["momentum"], body["step"], body["trail"]) == (63, 21, 5, 8)
    assert [p["symbol"] for p in body["points"]] == ["XLK", "XLF"]
    assert not body["survivorship"]  # an ETF holds whatever its index held then
    days, (xlk, spy) = aligned(["XLK", "SPY"])
    x, y = golden_rotation(xlk, spy, 63, 21)
    got = point(body, "XLK")
    assert (got["x"], got["y"]) == pytest.approx((x[-1], y[-1]), rel=1e-9)
    assert got["quadrant"] == (
        ("leading" if y[-1] >= 100 else "weakening")
        if x[-1] >= 100
        else ("improving" if y[-1] >= 100 else "lagging")
    )
    # Eight points five sessions apart, the oldest first, the last one today's.
    last = len(days) - 1
    assert [t["time"] for t in got["trail"]] == [
        days[last - 5 * k].isoformat() for k in range(7, -1, -1)
    ]
    assert got["trail"][-1] == {"time": LAST.isoformat(), "x": got["x"], "y": got["y"]}
    assert got["trail"][0]["x"] == pytest.approx(x[last - 35], rel=1e-9)


def test_the_lengths_and_the_trail_are_parameters(e2e_client: TestClient) -> None:
    body = e2e_client.get(
        "/api/sectors/rotation", params={"strength": 21, "momentum": 10, "points": 3, "step": 1}
    ).json()
    _, (xlf, spy) = aligned(["XLF", "SPY"])
    x, y = golden_rotation(xlf, spy, 21, 10)
    got = point(body, "XLF")
    assert (got["x"], got["y"]) == pytest.approx((x[-1], y[-1]), rel=1e-9)
    assert [t["x"] for t in got["trail"]] == pytest.approx(x[-3:], rel=1e-9)
    for bad in ({"strength": 4}, {"momentum": 1}, {"points": 0}, {"step": 0}):
        assert e2e_client.get("/api/sectors/rotation", params=bad).status_code == 422


def test_a_groups_members_rotate_around_its_benchmark(e2e_client: TestClient) -> None:
    body = e2e_client.get(
        "/api/sectors/rotation", params={"group": "Information Technology"}
    ).json()
    assert body["benchmark"]["symbol"] == "XLK"
    assert [p["symbol"] for p in body["points"]] == ["AAPL", "NVDA", "MSFT"]
    assert body["survivorship"]
    _, (aapl, xlk) = aligned(["AAPL", "XLK"])
    x, y = golden_rotation(aapl, xlk, 63, 21)
    assert (point(body, "AAPL")["x"], point(body, "AAPL")["y"]) == pytest.approx(
        (x[-1], y[-1]), rel=1e-9
    )
    # Against an index it is a price comparison, on Tel Aviv's own days.
    tel_aviv = e2e_client.get("/api/sectors/rotation", params={"group": "Tel Aviv 35"}).json()
    assert (tel_aviv["benchmark"]["symbol"], tel_aviv["basis"]) == ("TA35.TA", "price")
    _, (teva, index) = aligned(["TEVA.TA", "TA35.TA"], "close")
    x, _ = golden_rotation(teva, index, 63, 21)
    assert point(tel_aviv, "TEVA.TA")["x"] == pytest.approx(x[-1], rel=1e-9)
    assert e2e_client.get("/api/sectors/rotation", params={"group": "Nope"}).status_code == 404


def save_list(client: TestClient, name: str, *sections: list[str]) -> None:
    body = {
        "revision": 0,
        "sections": [{"title": f"S{k}", "symbols": s} for k, s in enumerate(sections)],
    }
    assert client.put(f"/api/watchlists/{name}", json=body).status_code == 200


def test_a_watchlists_symbols_rotate_around_the_market(e2e_client: TestClient) -> None:
    save_list(e2e_client, "Mine", ["AAPL", "SPY"], ["BTC-USD", "^GSPC"])
    body = e2e_client.get("/api/sectors/rotation", params={"watchlist": "Mine"}).json()
    assert (body["benchmark"]["symbol"], body["basis"]) == ("SPY", "total")
    # The market is the centre, not a point; the user's list is no choice of today's leaders.
    assert [p["symbol"] for p in body["points"]] == ["AAPL", "BTC-USD", "^GSPC"]
    assert (body["survivorship"], body["normalized"], body["converted"]) == (False, False, [])
    # A crypto on the market's days; an index, which pays no dividends, by price on both sides.
    for symbol, stem, column in (
        ("AAPL", "AAPL", "adj_close"),
        ("BTC-USD", "BTC-USD", "adj_close"),
        ("^GSPC", "_GSPC", "close"),
    ):
        _, (price, spy) = aligned([stem, "SPY"], column)
        x, y = golden_rotation(price, spy, 63, 21)
        got = point(body, symbol)
        assert (got["x"], got["y"]) == pytest.approx((x[-1], y[-1]), rel=1e-9)
    # The list of every day before one is saved has a map too; a name that is not there has none,
    # and an account's holdings are never read here.
    for name in ("Nope", "Holdings: Real"):
        missing = e2e_client.get("/api/sectors/rotation", params={"watchlist": name})
        assert (missing.status_code, missing.json()["code"]) == (404, "unknown_group")


def test_the_unsaved_default_list_has_a_map(tmp_path: Path) -> None:
    universe = (
        "[[symbols]]"
        + (E2E_DATA / "universe.toml").read_text(encoding="utf-8").split("[[symbols]]")[2]
    )
    with app_with(tmp_path, "", rate=False, base=universe) as client:  # SPY alone: no seeds
        assert client.get("/api/watchlists").json()["watchlists"][0]["revision"] == 0
        response = client.get("/api/sectors/rotation", params={"watchlist": "Default"})
        assert (response.status_code, response.json()["points"]) == (200, [])


def test_the_normalised_map_keeps_every_quadrant(e2e_client: TestClient) -> None:
    plain = e2e_client.get("/api/sectors/rotation").json()
    own = e2e_client.get("/api/sectors/rotation", params={"normalized": True}).json()
    assert own["normalized"]
    _, (xlk, spy) = aligned(["XLK", "SPY"])
    x, y = golden_normalized(xlk, spy, 63, 21)
    got = point(own, "XLK")
    assert (got["x"], got["y"]) == pytest.approx((x[-1], y[-1]), rel=1e-9)
    assert got["x"] != point(plain, "XLK")["x"]
    assert [p["quadrant"] for p in own["points"]] == [p["quadrant"] for p in plain["points"]]


def test_a_share_in_shekels_is_taken_to_dollars_against_the_market(tmp_path: Path) -> None:
    with app_with(tmp_path, RATE_SYMBOL, rate=True) as client:
        save_list(client, "Mine", ["TEVA.TA", "ILS=X"])
        body = client.get("/api/sectors/rotation", params={"watchlist": "Mine"}).json()
        days, (teva, spy) = aligned(["TEVA.TA", "SPY"])
        kept = [k for k, d in enumerate(days) if d.weekday() < 5]  # the rate's days
        dollars = [teva[k] / round(rate_on(days[k]), 6) for k in kept]
        x, y = golden_rotation(dollars, [spy[k] for k in kept], 63, 21)
        got = point(body, "TEVA.TA")
        assert (got["x"], got["y"]) == pytest.approx((x[-1], y[-1]), rel=1e-9)
        assert body["converted"] == [got["display"]]  # the rate itself is a price as it is
        assert point(body, "ILS=X")["x"] is not None


def test_without_the_rate_a_share_in_shekels_has_no_place(e2e_client: TestClient) -> None:
    save_list(e2e_client, "Mine", ["TEVA.TA", "AAPL"])
    body = e2e_client.get("/api/sectors/rotation", params={"watchlist": "Mine"}).json()
    assert (point(body, "TEVA.TA")["x"], body["converted"]) == (None, [])
    assert point(body, "AAPL")["x"] is not None


def test_a_symbol_that_stopped_trading_has_no_place_today(tmp_path: Path) -> None:
    with app_with(tmp_path, "", rate=False) as client:
        for stem, bars in (("AAPL", 60), ("MSFT", 5)):  # MSFT is a holiday week behind
            path = tmp_path / "fixtures" / "daily" / f"{stem}.csv"
            path.write_text(
                "\n".join(path.read_text(encoding="utf-8").splitlines()[:-bars]) + "\n",
                encoding="utf-8",
            )
        last = max(closes("AAPL")).isoformat()
        save_list(client, "Mine", ["AAPL", "MSFT"])
        body = client.get("/api/sectors/rotation", params={"watchlist": "Mine"}).json()
        apple = point(body, "AAPL")
        assert (apple["x"], apple["quadrant"], apple["trail"]) == (None, None, [])
        assert apple["stopped"] is not None
        assert apple["stopped"] < last
        assert point(body, "MSFT")["stopped"] is None
        assert point(body, "MSFT")["x"] is not None


@pytest.mark.parametrize("adjusted", [True, False])
@pytest.mark.parametrize("normalized", [True, False])
def test_the_indicator_is_the_maps_point_on_the_charts_prices(
    e2e_client: TestClient, adjusted: bool, normalized: bool
) -> None:
    """Against SPY: ADJ on is the map's total return, off its price return. The map reads the
    newest 1200 bars and the chart all of them, so the averages' seeds differ; after a thousand
    bars that is below the tenth digit."""
    save_list(e2e_client, "Mine", ["AAPL"])
    basis = "total" if adjusted else "price"
    params = {"watchlist": "Mine", "basis": basis, "normalized": normalized}
    got = point(e2e_client.get("/api/sectors/rotation", params=params).json(), "AAPL")
    drawn = e2e_client.post(
        "/api/indicators/compute",
        json={
            "id": "rotation",
            "symbol": "AAPL",
            "adjusted": adjusted,
            "params": {"benchmark": "SPY", "normalized": normalized},
        },
    ).json()["outputs"]
    last = {name: values[-1] for name, values in drawn.items()}
    assert (last["strength"], last["momentum"]) == pytest.approx((got["x"], got["y"]), rel=1e-9)
    assert ["leading", "weakening", "lagging", "improving"][int(last["quadrant"]) - 1] == got[
        "quadrant"
    ]


# ---------------------------------------------------------------- breadth

STOCKS = ["AAPL", "NVDA", "MSFT", "JPM"]
"""Every US stock of the e2e universe's sectors."""


def union(stems: list[str], tail: int = 1200) -> tuple[list[date], list[list[float]]]:
    """Each series' newest bars on the group's sessions: the days at least half of them have
    (NaN where one has none)."""
    series = [newest(s, "close", tail) for s in stems]
    days = sorted(
        d for d in {d for s in series for d in s} if 2 * sum(d in s for s in series) >= len(series)
    )
    return days, [[s.get(d, math.nan) for d in days] for s in series]


def test_breadth_of_every_us_stock_over_the_last_year(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/breadth").json()
    assert body["members"] == 4
    days, columns = union(STOCKS)
    first = next(i for i, d in enumerate(days) if d >= date(2025, 11, 20))  # a year before
    assert body["time"] == [d.isoformat() for d in days[first:]]
    above50, counted50 = golden_breadth_above(columns, 50)
    above200, counted200 = golden_breadth_above(columns, 200)
    assert body["above50"] == pytest.approx(above50[first:])
    assert body["above200"] == pytest.approx(above200[first:])
    # What the last day's shares are shares of.
    assert (body["counted50"], body["counted200"]) == (counted50[-1], counted200[-1]) == (4, 4)
    # Four members: a share is a multiple of 25.
    assert set(body["above200"]) <= {0.0, 25.0, 50.0, 75.0, 100.0}
    line = golden_advance_decline(columns)
    assert body["advance_decline"] == [v - line[first] for v in line[first:]]
    assert body["advance_decline"][0] == 0.0


def test_breadth_of_one_group_over_three_years(e2e_client: TestClient) -> None:
    body = e2e_client.get(
        "/api/sectors/breadth", params={"group": "Information Technology", "years": 3}
    ).json()
    assert body["members"] == 3
    assert body["time"][0] == "2023-11-20"  # three years before the group's own last day
    days, columns = union(["AAPL", "NVDA", "MSFT"])
    first = days.index(date(2023, 11, 20))
    assert body["above50"] == pytest.approx(golden_breadth_above(columns, 50)[0][first:])
    tel_aviv = e2e_client.get("/api/sectors/breadth", params={"group": "Tel Aviv 35"}).json()
    assert tel_aviv["members"] == 1
    assert set(tel_aviv["above50"]) <= {0.0, 100.0}  # one share: all or none
    assert date.fromisoformat(tel_aviv["time"][0]).weekday() in (6, 0, 1, 2, 3)
    assert e2e_client.get("/api/sectors/breadth", params={"group": "Nope"}).status_code == 404
    for bad in (0, 4):
        assert e2e_client.get("/api/sectors/breadth", params={"years": bad}).status_code == 422


def test_a_day_few_members_have_is_not_a_session_of_the_group(tmp_path: Path) -> None:
    """The queue refreshes the members one at a time: while only one of four has today's bar,
    the series ends on the last day at least half of them have."""
    fixtures = tmp_path / "fixtures"
    shutil.copytree(E2E_DATA / "daily", fixtures / "daily")
    with (fixtures / "daily" / "AAPL.csv").open("a", encoding="utf-8") as handle:
        handle.write("2026-11-23,1,1,1,1,1,1000.0\n")  # the Monday after: AAPL alone, far down
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=fixtures,
    )
    with TestClient(create_app(settings)) as client:
        body = client.get("/api/sectors/breadth").json()
        whole = client.get("/api/sectors/breadth", params={"group": "Tel Aviv 35"}).json()
    assert body["time"][-1] == LAST.isoformat()  # not the 23rd
    assert (body["members"], body["counted50"]) == (4, 4)
    assert whole["time"][-1] == LAST.isoformat()
