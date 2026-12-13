"""LP7 (pair symbols, the indexed scale, Baseline) only adds: a saved layout, the default chart,
an existing synthetic symbol and its bars, and a market symbol's bars read exactly as before.

Each ``fixtures/lp7_<name>_before.json`` was recorded on the code before LP7 (``LP7_RECORD=1``,
commit ``65abb523``).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.settings import AppSettings

FIXTURES = Path(__file__).parents[1] / "fixtures"

LAYOUT: dict[str, Any] = {
    "revision": 0,
    "grid": "2x2",
    "active": 0,
    "charts": [
        {
            "symbol": "AAPL",
            "interval": "1D",
            "chart_type": "area",
            "line_source": "high",
            "scale_mode": "percent",
            "compare": ["SPY", "SYN:LP7WALK"],
            "indicators": [{"uid": "ema-1", "id": "ema", "params": {"length": 20}}],
        },
        {"symbol": "SYN:LP7WALK", "interval": "1h", "chart_type": "line", "scale_mode": "log"},
        {"symbol": "SPY", "interval": "1W", "chart_type": "heikin_ashi", "scale_mode": "normal"},
        {"symbol": "NVDA", "interval": "1D", "chart_type": "hollow", "scale_mode": "normal"},
    ],
}

DEFAULT_CHART: dict[str, Any] = {
    "interval": "1h",
    "chart_type": "bars",
    "line_source": "close",
    "scale_mode": "log",
    "indicators": [{"uid": "rsi-1", "id": "rsi", "params": {"length": 9}}],
}

WALK: dict[str, Any] = {
    "kind": "scenario",
    "name": "LP7WALK",
    "full_name": "LP7 random walk",
    "scenario": "random_walk",
    "seed": 7,
    "first_date": "2015-01-05",
    "bars": 300,
    "currency": "USD",
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _before(name: str, got: Any) -> Any:
    """The recorded response (``LP7_RECORD=1`` writes it, once, on the code before LP7)."""
    path = FIXTURES / f"lp7_{name}_before.json"
    if os.environ.get("LP7_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def _near(expected: Any) -> Any:
    """``expected`` with every float compared to 1e-12: a synthetic walk's ``exp`` and ``log`` come
    from the platform's libm, whose last bit differs between Linux (where it was recorded) and
    Windows. The market bars are read from fixtures and stay exact."""
    if isinstance(expected, float):
        return pytest.approx(expected, rel=1e-12, abs=0)
    if isinstance(expected, dict):
        return {k: _near(v) for k, v in expected.items()}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(expected, list):
        return [_near(v) for v in expected]  # pyright: ignore[reportUnknownVariableType]
    return expected


def _synthetic(client: TestClient) -> None:
    saved = client.put("/api/synthetic/SYN:LP7WALK", json={"revision": 0, "definition": WALK})
    assert saved.status_code == 200, saved.text


def test_a_saved_layout_reads_as_before(client: TestClient) -> None:
    _synthetic(client)
    saved = client.put("/api/layouts/lp7", json=LAYOUT)
    assert saved.status_code == 200, saved.text
    got = {k: v for k, v in client.get("/api/layouts/lp7").json().items() if k != "updated_at"}
    assert got == _before("layout", got)


def test_the_default_chart_reads_as_before(client: TestClient) -> None:
    doc = AppSettings().model_dump(mode="json")
    doc["chart"]["default_chart"] = DEFAULT_CHART
    saved = client.put("/api/settings", json={"revision": 0, "settings": doc})
    assert saved.status_code == 200, saved.text
    got = client.get("/api/settings").json()["settings"]["chart"]
    assert got == _before("default_chart", got)


def test_a_synthetic_symbol_and_its_bars_read_as_before(client: TestClient) -> None:
    _synthetic(client)
    got: dict[str, Any] = {
        "definition": client.get("/api/synthetic/SYN:LP7WALK").json(),
        "symbol": next(
            s for s in client.get("/api/symbols").json() if s["symbol"] == "SYN:LP7WALK"
        ),
    }
    # LP7 adds one field to every symbol, null but on a pair: the rest reads as before.
    assert got["symbol"].pop("legs") is None
    for interval in ("1D", "1h", "1W"):
        bars = client.get(
            "/api/bars", params={"symbol": "SYN:LP7WALK", "interval": interval, "limit": 40}
        )
        assert bars.status_code == 200, bars.text
        got[interval] = bars.json()
    assert got == _near(_before("synthetic", got))


@pytest.mark.parametrize("adjusted", [True, False])
def test_a_market_symbols_bars_read_as_before(client: TestClient, adjusted: bool) -> None:
    got: dict[str, Any] = {}
    for symbol, interval in (("AAPL", "1D"), ("TEVA.TA", "1D"), ("AAPL", "1h")):
        bars = client.get(
            "/api/bars",
            params={"symbol": symbol, "interval": interval, "limit": 40, "adjusted": adjusted},
        )
        assert bars.status_code == 200, bars.text
        got[f"{symbol}|{interval}"] = bars.json()
    assert got == _before(f"bars_{'adj' if adjusted else 'raw'}", got)


def test_the_new_chart_type_and_scale_are_saved(client: TestClient) -> None:
    """LP7's Baseline and Indexed to 100 round trip in a layout and in the default chart."""
    chart = {"symbol": "AAPL", "interval": "1D", "chart_type": "baseline", "scale_mode": "indexed"}
    layout = {"revision": 0, "grid": "1x1", "active": 0, "charts": [chart]}
    assert client.put("/api/layouts/lp7new", json=layout).status_code == 200
    got = client.get("/api/layouts/lp7new").json()["charts"][0]
    assert (got["chart_type"], got["scale_mode"]) == ("baseline", "indexed")
    doc = AppSettings().model_dump(mode="json")
    doc["chart"]["default_chart"] = {**DEFAULT_CHART, "chart_type": "baseline"}
    doc["chart"]["default_chart"]["scale_mode"] = "indexed"
    saved = client.put("/api/settings", json={"revision": 0, "settings": doc})
    assert saved.status_code == 200, saved.text
    default = client.get("/api/settings").json()["settings"]["chart"]["default_chart"]
    assert (default["chart_type"], default["scale_mode"]) == ("baseline", "indexed")
