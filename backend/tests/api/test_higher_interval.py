"""LP8: ``POST /api/indicators/compute`` with ``indicator_interval``, an indicator from a longer
interval on the chart's bars (ADR 0160), against a scalar golden loop of the mapping on every bar.

The rule is the strategies' (``align_context``, ADR 0036): a daily, weekly or monthly bar reaches
the chart bars of a **later** day, week or month (of their session date); an intraday one once its
nominal end has passed the chart bar's end.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import indicators as indicators_api
from app.indicators.catalog import CATALOG

#: The indicators that cannot take another interval (LP8 answer 4).
BLOCKED = {
    "ichimoku",  # drawn off its bars (XY5, ADR 0177)
    "vwap",
    "order_flow",
    "opening_range",
    "avwap",
    "news",
    "auction_volume",
    "calendar",
    "espp_price",
    "pivots",
    "prev_hlc",  # reads the periods before already: on a longer interval, two back
}
SECONDS = {"1h": 3600, "4h": 4 * 3600}


@pytest.fixture
def client(api: TestClient) -> TestClient:
    return api


def _compute(client: TestClient, **body: Any) -> Any:
    response = client.post("/api/indicators/compute", json={"symbol": "AAPL", **body})
    assert response.status_code == 200, response.text
    return response.json()


def _own(client: TestClient, symbol: str, interval: str, indicator: str, params: Any) -> Any:
    """The indicator on its own interval's bars, the whole history (the values to map)."""
    return _compute(client, symbol=symbol, interval=interval, id=indicator, params=params)


def _zone(client: TestClient, symbol: str) -> ZoneInfo:
    info = next(s for s in client.get("/api/symbols").json() if s["symbol"] == symbol)
    return ZoneInfo(info["timezone"])


def _day(t: int | str, zone: ZoneInfo | timezone) -> date:
    if isinstance(t, str):
        return date.fromisoformat(t)
    return datetime.fromtimestamp(t, UTC).astimezone(zone).date()


def _key(d: date, interval: str) -> tuple[int, ...]:
    if interval == "1D":
        return (d.toordinal(),)
    if interval == "1W":
        return (d.toordinal() - d.weekday(),)
    return (d.year, d.month)


def _golden(
    chart: list[int | str], chart_iv: str, higher: list[int | str], higher_iv: str, zone: ZoneInfo
) -> list[int]:
    """For each chart bar, the index of the last higher bar closed by then (-1: none), one bar at
    a time, as the rule is written."""
    out: list[int] = []
    for t in chart:
        last = -1
        for j, h in enumerate(higher):
            if higher_iv in SECONDS:
                assert isinstance(t, int)
                assert isinstance(h, int)
                closed = h + SECONDS[higher_iv] <= t + SECONDS[chart_iv]
            else:
                closed = _key(_day(h, UTC), higher_iv) < _key(_day(t, zone), higher_iv)
            if closed:
                last = j
        out.append(last)
    return out


def _mapped(own: Any, index: list[int], output: str) -> list[float | None]:
    values = own["outputs"][output]
    return [None if j < 0 else values[j] for j in index]


def _same(got: list[float | None], want: list[float | None]) -> None:
    g = np.array([np.nan if v is None else v for v in got])
    w = np.array([np.nan if v is None else v for v in want])
    np.testing.assert_allclose(g, w, rtol=1e-12, atol=1e-12, equal_nan=True)


@pytest.mark.parametrize(
    ("symbol", "chart", "higher", "indicator", "params", "output", "start"),
    [
        ("AAPL", "1h", "1D", "ema", {"length": 20}, "ma", None),
        ("AAPL", "1h", "4h", "rsi", {"length": 14}, "rsi", None),
        ("AAPL", "1h", "1W", "sma", {"length": 5}, "ma", None),
        ("BTC-USD", "1h", "1D", "ema", {"length": 10}, "ma", None),  # a market that never closes
        ("AAPL", "1D", "1W", "ema", {"length": 20}, "ma", 1_600_000_000),
        ("TEVA.TA", "1D", "1W", "sma", {"length": 10}, "ma", 1_600_000_000),  # Tel Aviv
        ("AAPL", "1W", "1M", "sma", {"length": 6}, "ma", 1_500_000_000),
    ],
)
def test_the_mapped_values_match_a_scalar_loop_on_every_bar(
    client: TestClient,
    symbol: str,
    chart: str,
    higher: str,
    indicator: str,
    params: dict[str, Any],
    output: str,
    start: int | None,
) -> None:
    body = {"symbol": symbol, "interval": chart, "id": indicator, "params": params}
    got = _compute(client, **body, indicator_interval=higher, **({"start": start} if start else {}))
    own = _own(client, symbol, higher, indicator, params)
    index = _golden(got["time"], chart, own["time"], higher, _zone(client, symbol))
    assert max(index) > 0
    _same(got["outputs"][output], _mapped(own, index, output))
    assert got["id"] == indicator
    assert got["display_shift"] == 0


def test_a_daily_ema_changes_once_a_session_on_its_first_bar(client: TestClient) -> None:
    got = _compute(client, interval="1h", id="ema", params={"length": 20}, indicator_interval="1D")
    zone = _zone(client, "AAPL")
    days = [_day(t, zone) for t in got["time"]]
    values = got["outputs"]["ma"]
    changes = [k for k in range(1, len(values)) if values[k] != values[k - 1]]
    assert changes
    assert all(days[k] != days[k - 1] for k in changes)  # only where a new session starts


def test_markers_are_kept_on_the_first_chart_bar_of_each_higher_bar(client: TestClient) -> None:
    got = _compute(client, interval="1h", id="ma_cross", params={}, indicator_interval="1D")
    markers = [o.name for o in CATALOG["ma_cross"].outputs if o.plot == "markers"]
    assert markers
    zone = _zone(client, "AAPL")
    days = [_day(t, zone) for t in got["time"]]
    for name in markers:
        values = got["outputs"][name]
        for k in range(1, len(values)):
            if values[k] is not None and days[k] == days[k - 1]:
                pytest.fail(f"{name} repeated on bar {k} of the same session")


def test_a_higher_bar_that_has_not_closed_is_not_read(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A live chart: the 4h bar that is still open stays out, so the hour that ends with it keeps
    the last closed one (the replay cut and the past need nothing: those bars have closed)."""
    body = {"interval": "1h", "id": "sma", "params": {"length": 2}, "indicator_interval": "4h"}
    full = _compute(client, **body)
    hours: list[int] = full["time"]
    own = _own(client, "AAPL", "4h", "sma", {"length": 2})
    four: list[int] = own["time"]
    # A full 4h block (09:30-13:30) in the middle, and the hour bar that ends with it.
    b, k = next(
        (j, hours.index(four[j] + 3 * 3600))
        for j in range(len(four) // 2, len(four))
        if four[j] + 3 * 3600 in hours
    )
    assert full["outputs"]["ma"][k] == own["outputs"]["ma"][b]
    monkeypatch.setattr(indicators_api, "now", lambda: float(four[b] + 3600))  # the block is open
    live = _compute(client, **body)
    assert live["outputs"]["ma"][k] == own["outputs"]["ma"][b - 1]
    assert live["outputs"]["ma"][: k - 3] == full["outputs"]["ma"][: k - 3]


@pytest.mark.parametrize("indicator", sorted(BLOCKED))
def test_an_indicator_that_cannot_take_another_interval_is_refused(
    client: TestClient, indicator: str
) -> None:
    response = client.post(
        "/api/indicators/compute",
        json={"symbol": "AAPL", "interval": "1h", "id": indicator, "indicator_interval": "1D"},
    )
    assert response.status_code == 422, response.text
    assert "another interval" in response.json()["detail"]


@pytest.mark.parametrize(
    ("chart", "higher", "reason"),
    [
        ("1h", "1h", "must be longer"),
        ("1D", "4h", "must be longer"),
        ("1D", "5m", "is one of 1h, 4h"),
        ("5m", "90m", "is one of 1h, 4h"),
    ],
)
def test_an_interval_not_longer_than_the_charts_is_refused(
    client: TestClient, chart: str, higher: str, reason: str
) -> None:
    response = client.post(
        "/api/indicators/compute",
        json={"symbol": "AAPL", "interval": chart, "id": "ema", "indicator_interval": higher},
    )
    assert response.status_code == 422, response.text
    assert reason in response.json()["detail"]


def test_the_registry_says_which_indicators_take_another_interval(client: TestClient) -> None:
    listed = {s["id"]: s["higher_interval"] for s in client.get("/api/indicators").json()}
    assert {i for i, ok in listed.items() if not ok} == BLOCKED
    assert all(spec.higher_interval == (i not in BLOCKED) for i, spec in CATALOG.items())


def test_without_an_indicator_interval_nothing_changes(client: TestClient) -> None:
    plain = _compute(client, interval="1h", id="ema", params={"length": 20})
    same = _compute(client, interval="1h", id="ema", params={"length": 20}, indicator_interval=None)
    assert plain == same


def test_a_strategy_reads_a_4h_indicator_as_a_hand_walk_does(client: TestClient) -> None:
    """Swing (1h decisions) may read 4h since LP8: an entry where the close is above the 4h SMA 2
    of the last 4h block closed by then, walked bar by bar by hand."""
    strategy = {
        "kind": "rules",
        "profile": "swing",
        "indicators": [{"id": "sma", "params": {"length": 2}, "interval": "4h"}],
        "long": {
            "entry": [[{"left": {"price": "close"}, "op": "gt",
                        "right": {"indicator": 0, "output": "ma"}}]],
        },
    }  # fmt: skip
    response = client.post("/api/strategies/signals", json={"symbol": "AAPL", "strategy": strategy})
    assert response.status_code == 200, response.text
    entries = response.json()["long_entry"]
    hours = client.get("/api/bars", params={"symbol": "AAPL", "interval": "1h", "limit": 5000})
    four = client.get("/api/bars", params={"symbol": "AAPL", "interval": "4h", "limit": 5000})
    h, f = hours.json()["bars"], four.json()["bars"]
    want: list[int] = []
    for bar in h:
        closed = [b for b in f if b["time"] + 4 * 3600 <= bar["time"] + 3600]
        if len(closed) >= 2 and bar["close"] > (closed[-1]["close"] + closed[-2]["close"]) / 2:
            want.append(bar["time"])
    assert entries
    assert entries == want[-len(entries) :]
    assert set(entries) <= set(want)


def _chart(indicators: list[dict[str, Any]]) -> dict[str, Any]:
    return {"symbol": "AAPL", "interval": "1h", "chart_type": "candles", "scale_mode": "normal",
            "indicators": indicators}  # fmt: skip


def test_the_interval_round_trips_in_a_layout_the_default_chart_and_my_defaults(
    client: TestClient,
) -> None:
    ema = {"uid": "ema-1", "id": "ema", "params": {"length": 20}, "interval": "1D"}
    layout = {"revision": 0, "grid": "1x1", "active": 0, "charts": [_chart([ema])]}
    assert client.put("/api/layouts/lp8", json=layout).status_code == 200
    assert client.get("/api/layouts/lp8").json()["charts"][0]["indicators"][0]["interval"] == "1D"
    doc = client.get("/api/settings").json()["settings"]
    doc["chart"]["default_chart"] = {**_chart([ema]), "interval": "1h"}
    del doc["chart"]["default_chart"]["symbol"]
    doc["my_defaults"]["indicators"] = {"rsi": {"params": {"length": 9}, "interval": "1W"}}
    saved = client.put("/api/settings", json={"revision": 0, "settings": doc})
    assert saved.status_code == 200, saved.text
    got = client.get("/api/settings").json()["settings"]
    assert got["chart"]["default_chart"]["indicators"][0]["interval"] == "1D"
    assert got["my_defaults"]["indicators"]["rsi"]["interval"] == "1W"


def test_an_interval_outside_the_list_is_refused_where_it_is_saved(client: TestClient) -> None:
    ema = {"uid": "ema-1", "id": "ema", "interval": "5m"}
    layout = {"revision": 0, "grid": "1x1", "active": 0, "charts": [_chart([ema])]}
    assert client.put("/api/layouts/lp8", json=layout).status_code == 422
    doc = client.get("/api/settings").json()["settings"]
    doc["my_defaults"]["indicators"] = {"vwap": {"interval": "1D"}}
    refused = client.put("/api/settings", json={"revision": 0, "settings": doc})
    assert refused.status_code == 422
    assert "another interval" in refused.json()["detail"]


def test_a_template_keeps_the_interval_and_names_a_blocked_one(client: TestClient) -> None:
    registry = {s["id"]: s for s in client.get("/api/indicators").json()}

    def item(indicator: str, interval: str | None) -> dict[str, Any]:
        spec = registry[indicator]
        params = {p["name"]: p["default"] for p in spec["params"]}
        return {"id": indicator, "version": spec["version"], "params": params, "interval": interval}

    body = {"revision": 0, "items": [item("ema", "1D"), item("rsi", None)]}
    saved = client.put("/api/templates/LP8", json=body)
    assert saved.status_code == 200, saved.text
    assert [i.get("interval") for i in saved.json()["items"]] == ["1D", None]
    refused = client.put("/api/templates/VWAP", json={"revision": 0, "items": [item("vwap", "1D")]})
    assert refused.status_code == 422
    assert "cannot be computed on another interval" in refused.json()["detail"]


def test_a_window_that_starts_mid_session_does_not_repeat_its_marker(client: TestClient) -> None:
    # LP11: the window's first bar always counted as its higher bar's first, so a cross from the
    # day before was drawn again at the chart's left edge (the chart's first loaded hour).
    body: dict[str, Any] = {
        "interval": "1h",
        "id": "ma_cross",
        "params": {"fast_length": 3, "slow_length": 5},
        "indicator_interval": "1D",
    }
    full = _compute(client, **body)
    times: list[int] = full["time"]
    crosses = full["outputs"]["crosses"]
    zone = _zone(client, "AAPL")
    k = next(
        j
        for j in range(1, len(times) - 2)
        if crosses[j] is not None and _day(times[j], zone) == _day(times[j + 2], zone)
    )
    cut = _compute(client, **body, start=times[k + 2])  # two hours after the marker, same day
    assert cut["time"][0] == times[k + 2]
    assert cut["outputs"]["crosses"][0] is None
