"""Pair symbols through the API (LP7): opened from two symbols, their bars against their legs'
bars (adjusted and not, every interval), the dollar leg, the refusals, and the delete."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.synthetic import fill_pair_calendars
from app.data.bar_service import BarService, BarsResult
from app.data.universe import Universe
from app.errors import SymbolNotFoundError
from app.models.bars import Interval
from app.models.symbols import SymbolInfo
from app.models.synthetic import PairDefinition
from app.planner.data import AssetRequest, asset_info
from app.planner.market import PlanError
from app.storage.synthetic import SyntheticSymbols

DAY = 86_400


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _open(client: TestClient, a: str, b: str, op: str = "ratio") -> Any:
    return client.post("/api/synthetic/pairs", json={"a": a, "b": b, "op": op})


def _bars(client: TestClient, symbol: str, interval: str = "1D", **params: Any) -> dict[str, Any]:
    got = client.get(
        "/api/bars", params={"symbol": symbol, "interval": interval, "limit": 50_000, **params}
    )
    assert got.status_code == 200, got.text
    return got.json()


def _columns(doc: dict[str, Any]) -> dict[str, Any]:
    bars = doc["bars"]
    return {
        "time": [b["time"] for b in bars],
        **{k: np.array([b[k] for b in bars]) for k in ("open", "high", "low", "close")},
    }


def _pick(c: dict[str, Any], shared: list[str]) -> dict[str, Any]:
    times: list[str] = c["time"]
    rows = [times.index(t) for t in shared]
    return {"time": shared, "open": c["open"][rows], "close": c["close"][rows]}


def _joined(a: dict[str, Any], b: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    shared = sorted(set(a["time"]) & set(b["time"]))
    return _pick(a, shared), _pick(b, shared)


def _f(op: str, x: Any, y: Any) -> Any:
    return x / y if op == "ratio" else x - y


def test_a_pair_opens_once_and_is_listed(client: TestClient) -> None:
    first = _open(client, "aapl", "SPY")
    assert first.status_code == 200, first.text
    doc = first.json()
    assert doc["symbol"] == "SYN:AAPL_SPY"
    assert doc["definition"]["kind"] == "pair"
    assert doc["last_date"] is None
    # Typed again: the same saved pair, never a conflict.
    again = _open(client, "AAPL", "SPY")
    assert again.status_code == 200
    assert again.json()["revision"] == doc["revision"]
    info = next(s for s in client.get("/api/symbols").json() if s["symbol"] == "SYN:AAPL_SPY")
    assert (info["display"], info["type"], info["exchange"]) == ("AAPL/SPY", "synthetic", "Pair")
    assert info["legs"] == ["AAPL", "SPY"]
    assert info["has_volume"] is False
    assert info["decimals"] == 4  # a ratio near 0.4 needs more than 2 digits
    assert _open(client, "AAPL", "SPY", "spread").json()["symbol"] == "SYN:AAPL-SPY"


@pytest.mark.parametrize(
    ("a", "b", "op", "symbol", "display"),
    [
        ("^GSPC", "AAPL", "ratio", "SYN:^GSPC_AAPL", "SPX/AAPL"),
        ("BTC-USD", "^GSPC", "spread", "SYN:BTC-USD-^GSPC", "BTC-SPX"),  # a's ticker has a minus
    ],
)
def test_a_pair_is_named_by_its_legs_short_names(
    client: TestClient, a: str, b: str, op: str, symbol: str, display: str
) -> None:
    """FL1 (ADR 0245): in the list and resolved; its symbol, its legs, its long name and what is
    saved are as before."""
    saved = _open(client, a, b, op).json()
    definition = saved["definition"]
    assert (saved["symbol"], definition["a"], definition["b"]) == (symbol, a, b)
    listed = next(s for s in client.get("/api/symbols").json() if s["symbol"] == symbol)
    assert (listed["display"], listed["legs"]) == (display, [a, b])
    assert listed["name"] == definition["full_name"]
    resolved = cast(FastAPI, client.app).state.universe.resolve(symbol)
    assert (resolved.symbol, resolved.display, resolved.legs) == (symbol, display, [a, b])


def test_a_market_symbols_bars_are_unchanged_by_a_pair(client: TestClient) -> None:
    before = _bars(client, "AAPL")
    assert _open(client, "AAPL", "SPY").status_code == 200
    assert _bars(client, "AAPL") == before


@pytest.mark.parametrize("adjusted", [True, False])
@pytest.mark.parametrize("op", ["ratio", "spread"])
def test_daily_bars_are_the_legs_joined(client: TestClient, adjusted: bool, op: str) -> None:
    symbol = _open(client, "AAPL", "SPY", op).json()["symbol"]
    pair = _columns(_bars(client, symbol, adjusted=adjusted))
    a, b = _joined(
        _columns(_bars(client, "AAPL", adjusted=adjusted)),
        _columns(_bars(client, "SPY", adjusted=adjusted)),
    )
    assert pair["time"] == a["time"]
    np.testing.assert_allclose(pair["open"], _f(op, a["open"], b["open"]), rtol=1e-12)
    np.testing.assert_allclose(pair["close"], _f(op, a["close"], b["close"]), rtol=1e-12)
    np.testing.assert_allclose(pair["high"], np.maximum(pair["open"], pair["close"]))
    np.testing.assert_allclose(pair["low"], np.minimum(pair["open"], pair["close"]))


def test_adjusted_and_raw_differ_by_the_dividends(client: TestClient) -> None:
    symbol = _open(client, "AAPL", "SPY", "spread").json()["symbol"]
    adj, raw = _bars(client, symbol, adjusted=True), _bars(client, symbol, adjusted=False)
    assert (adj["adjusted"], raw["adjusted"]) == (True, False)
    assert _columns(adj)["close"][0] != _columns(raw)["close"][0]
    assert _columns(adj)["close"][-1] == pytest.approx(_columns(raw)["close"][-1])


def test_weekly_bars_are_the_daily_pair_resampled(client: TestClient) -> None:
    symbol = _open(client, "AAPL", "SPY").json()["symbol"]
    daily, weekly = _columns(_bars(client, symbol)), _columns(_bars(client, symbol, "1W"))
    assert weekly["close"][-1] == pytest.approx(daily["close"][-1])
    assert weekly["high"].max() == pytest.approx(daily["high"].max())


def test_intraday_bars_join_on_time(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """The fixtures' only hourly legs (AAPL on the half hour, BTC-USD on the hour) share no bar:
    BTC-USD's hourly bars are made AAPL's every other bar, doubled, so the join has a known
    answer."""
    service = cast("BarService", client.app.state.bar_service)  # type: ignore[attr-defined]
    real = service.get_bars

    def legs(symbol: str, interval: Interval, **kwargs: Any) -> BarsResult:
        if symbol != "BTC-USD":
            return real(symbol, interval, **kwargs)
        got = real("AAPL", interval, **kwargs)
        half = got.frame.take(slice(0, None, 2))
        doubled = replace(half, open=half.open * 2, close=half.close * 2)
        return replace(got, frame=doubled)

    monkeypatch.setattr(service, "get_bars", legs)
    symbol = _open(client, "AAPL", "BTC-USD").json()["symbol"]
    pair = service.get_bars(symbol, Interval.H1, limit=10_000).frame
    aapl = real("AAPL", Interval.H1, limit=10_000).frame
    assert pair.time.tolist() == aapl.time[::2].tolist()
    np.testing.assert_allclose(pair.close, 0.5, rtol=1e-12)
    assert pair.session is not None  # AAPL's sessions, for the session-anchored indicators


def test_until_cuts_both_legs(client: TestClient) -> None:
    symbol = _open(client, "AAPL", "SPY").json()["symbol"]
    cut = _bars(client, symbol, until="2023-06-30", adjusted=False)
    assert cut["bars"][-1]["time"] <= "2023-06-30"
    assert cut["bars"] == _bars(client, symbol, end="2023-06-30", adjusted=False)["bars"]


def test_a_shekel_leg_is_in_dollars_at_the_rate_before_its_day(client: TestClient) -> None:
    doc = _open(client, "TEVA.TA", "SPY").json()
    assert (doc["definition"]["currency"], doc["definition"]["dollars"]) == ("USD", "a")
    pair = _columns(_bars(client, doc["symbol"], adjusted=False))
    a, b = _joined(
        _columns(_bars(client, "TEVA.TA", adjusted=False)),
        _columns(_bars(client, "SPY", adjusted=False)),
    )
    rates = client.get("/api/macro/series/usd_ils_boi")
    assert rates.status_code == 200, rates.text
    points = rates.json()["points"]
    days = np.array([np.datetime64(p["date"], "D").astype(int) for p in points])
    values = np.array([p["value"] for p in points])
    bar_days = np.array([np.datetime64(t, "D").astype(int) for t in a["time"]])
    index = np.searchsorted(days, bar_days, side="left") - 1
    keep = index >= 0
    expected = a["close"][keep] / values[index[keep]] / b["close"][keep]
    assert pair["time"] == [t for t, k in zip(a["time"], keep, strict=True) if k]
    np.testing.assert_allclose(pair["close"], expected, rtol=1e-12)


def test_two_shekel_legs_stay_in_shekels(client: TestClient) -> None:
    doc = _open(client, "TEVA.TA", "TA35.TA").json()
    assert (doc["definition"]["currency"], doc["definition"]["dollars"]) == ("ILS", None)


def test_a_spread_at_or_below_zero_is_refused_where_a_positive_price_is_needed(
    client: TestClient,
) -> None:
    symbol = _open(client, "AAPL", "SPY", "spread").json()["symbol"]
    drawn = _columns(_bars(client, symbol))
    assert (drawn["close"] <= 0).any()  # AAPL below SPY: the chart draws it all the same
    computed = client.post(
        "/api/indicators/compute",
        json={"id": "sma", "symbol": symbol, "interval": "1D", "params": {"length": 20}},
    )
    assert computed.status_code == 200, computed.text
    risk = client.get("/api/risk", params={"symbol": symbol, "interval": "1D"})
    assert risk.status_code == 422
    assert risk.json()["code"] == "pair_not_positive"
    # A ratio is always positive: the same feature works.
    ratio = _open(client, "AAPL", "SPY").json()["symbol"]
    assert client.get("/api/risk", params={"symbol": ratio, "interval": "1D"}).status_code == 200


@pytest.mark.parametrize(
    ("a", "b", "why"),
    [
        ("AAPL", "AAPL", "two different"),
        ("AAPL", "NOPE", "not a market symbol"),
        ("AAPL", "SYN:AAPL_SPY", "not a market symbol"),
    ],
)
def test_what_cannot_be_a_pair(client: TestClient, a: str, b: str, why: str) -> None:
    _open(client, "AAPL", "SPY")
    got = _open(client, a, b)
    assert got.status_code == 422
    assert why in got.json()["detail"]


def test_a_pair_symbol_is_never_longer_than_twenty() -> None:
    with pytest.raises(ValueError, match="longer than 20"):
        PairDefinition(a="ABCDEFGHIJ", b="KLMNOPQRS")


def test_seconds_are_refused(client: TestClient) -> None:
    symbol = _open(client, "AAPL", "SPY").json()["symbol"]
    got = client.get("/api/bars", params={"symbol": symbol, "interval": "1s"})
    assert got.status_code == 422


def test_the_planner_refuses_a_pair(client: TestClient) -> None:
    _open(client, "AAPL", "SPY")
    universe = cast("Universe", client.app.state.universe)  # type: ignore[attr-defined]
    with pytest.raises(PlanError, match="cannot be bought"):
        asset_info(universe, AssetRequest("SYN:AAPL_SPY"))


def test_a_pair_is_deleted_like_any_synthetic_symbol(client: TestClient) -> None:
    revision = _open(client, "AAPL", "SPY").json()["revision"]
    gone = client.delete("/api/synthetic/SYN:AAPL_SPY", params={"revision": revision})
    assert gone.status_code == 204
    symbols = [s["symbol"] for s in client.get("/api/symbols").json()]
    assert "SYN:AAPL_SPY" not in symbols


def test_a_pairs_quote_reads_its_legs_without_a_download(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The watchlist's quotes read the cache only (E1): a pair's legs come from the reader, and
    a leg that is gone gives that row an error, not the whole call."""
    service = cast("BarService", client.app.state.bar_service)  # type: ignore[attr-defined]
    symbol = _open(client, "AAPL", "SPY").json()["symbol"]
    cached = {s: service.daily(service.resolve(s)) for s in ("AAPL", "SPY")}
    read: list[str] = []

    def reader(info: Any) -> Any:
        read.append(info.symbol)
        return cached[info.symbol]

    def no_download(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("a quote downloaded a leg")

    monkeypatch.setattr(service, "history", no_download)
    quote = service.quote(symbol, reader)
    assert sorted(read) == ["AAPL", "SPY"]
    shared = np.intersect1d(cached["AAPL"].frame.time, cached["SPY"].frame.time)[-1]
    a, b = (cached[s].frame for s in ("AAPL", "SPY"))
    expected = a.close[a.time == shared][0] / b.close[b.time == shared][0]
    assert quote.last == pytest.approx(expected, rel=1e-12)
    assert service.quote(symbol, lambda _info: None).pending

    real = service.resolve

    def gone(name: str) -> Any:
        if name == "SPY":
            raise SymbolNotFoundError("Unknown symbol: SPY")
        return real(name)

    monkeypatch.setattr(service, "resolve", gone)
    assert service.quote(symbol, reader).error == "Unknown symbol: SPY"


def test_scrolling_back_loads_a_page_of_each_leg(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scrolling a pair's intraday chart back asks each leg for an older page, as its own chart
    does; a first page does not."""
    service = cast("BarService", client.app.state.bar_service)  # type: ignore[attr-defined]
    symbol = _open(client, "AAPL", "BTC-USD").json()["symbol"]
    pages: list[tuple[str, int, int]] = []

    def load_older(info: Any, _interval: Any, cached: Any, before: int, limit: int) -> Any:
        pages.append((info.symbol, before, limit))
        return cached

    monkeypatch.setattr(service, "_load_older", load_older)
    service.get_bars(symbol, Interval.H1, limit=500, load_older=True)
    assert pages == []
    service.get_bars(symbol, Interval.H1, limit=500, before=1_700_000_000, load_older=True)
    assert pages == [("AAPL", 1_700_000_000, 500), ("BTC-USD", 1_700_000_000, 500)]


def test_a_pair_put_under_another_symbol_is_refused(client: TestClient) -> None:
    """A leg named by its display (SPX for ^GSPC) is stored as the universe's symbol, so a PUT
    whose path keeps the display is refused instead of saved under another symbol."""
    body = {"revision": 0, "definition": {"kind": "pair", "a": "SPX", "b": "AAPL", "op": "ratio"}}
    got = client.put("/api/synthetic/SYN:SPX_AAPL", json=body)
    assert got.status_code == 422, got.text
    assert "SYN:^GSPC_AAPL" in got.json()["detail"]
    assert client.get("/api/synthetic/SYN:SPX_AAPL").status_code == 404


@pytest.mark.parametrize(
    ("a", "b", "calendar", "always_open"),
    [("AAPL", "SPY", "nyse", False), ("BTC-USD", "SPY", "always", True)],
)
def test_a_pair_keeps_its_first_legs_calendar(
    client: TestClient, a: str, b: str, calendar: str, always_open: bool
) -> None:
    # LP11: a pair took Monday-to-Friday whatever its leg A: a crypto pair closed at 16:00 UTC and
    # an NYSE pair missed the half days' early close.
    symbol = _open(client, a, b).json()["symbol"]
    info = next(s for s in client.get("/api/symbols").json() if s["symbol"] == symbol)
    assert info["calendar"] == calendar
    assert info["exchange"] == "Pair"  # shown as before
    parsed = SymbolInfo.model_validate(info)
    assert parsed.never_closes is always_open  # its sessions are its first leg's
    assert parsed.always_open is False  # no coin's live feed or seconds: its data is its legs'
    assert info["has_seconds"] is False
    plain = next(s for s in client.get("/api/symbols").json() if s["symbol"] == "AAPL")
    assert "calendar" not in plain  # every other symbol reads as before


def test_a_pair_saved_before_lp11_takes_its_calendar_at_start(client: TestClient) -> None:
    state = cast(FastAPI, client.app).state
    store = cast("SyntheticSymbols", state.synthetic)
    for a in ("AAPL", "BTC-USD", "GONE"):  # as LP7 saved them: no calendar
        store.put(PairDefinition(a=a, b="SPY", op="spread", timezone="America/New_York"), 0)
    fill_pair_calendars(store, state.universe)
    calendars = {d.a: d.calendar for _, d in store.all() if isinstance(d, PairDefinition)}
    assert calendars == {"AAPL": "nyse", "BTC-USD": "always", "GONE": None}
    info = store.info("SYN:BTC-USD-SPY")
    assert info is not None
    assert info.never_closes
