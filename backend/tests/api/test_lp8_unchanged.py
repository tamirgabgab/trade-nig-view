"""LP8 (an indicator from another interval) only adds: a saved layout, the default chart, a
template, My defaults, an indicator's values, a backtest whose strategy reads a context interval
and an indicator alert read exactly as before.

Each ``fixtures/lp8_<name>_before.json`` was recorded on the code before LP8 (``LP8_RECORD=1``,
commit ``b57e8804``). LP8 adds one field, ``interval``, to an indicator of a layout, of the default
chart, of a template and of My defaults: it reads null on everything saved before, and is checked
so explicitly.
"""

from __future__ import annotations

import itertools
import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data import alerts as alerts_module
from app.data.alerts import AlertService
from app.models.settings import AppSettings

FIXTURES = Path(__file__).parents[1] / "fixtures"

STYLE = {"color": "#2962FF", "line_width": 2, "line_style": "dashed", "visible": True}
LAYOUT: dict[str, Any] = {
    "revision": 0,
    "grid": "1x2",
    "active": 0,
    "charts": [
        {
            "symbol": "AAPL",
            "interval": "1h",
            "chart_type": "candles",
            "scale_mode": "normal",
            "indicators": [
                {"uid": "ema-1", "id": "ema", "params": {"length": 20}, "styles": {"ma": STYLE}},
                {"uid": "rsi-2", "id": "rsi", "params": {}, "visible": False, "pane_stretch": 2},
            ],
        },
        {
            "symbol": "SPY",
            "interval": "1D",
            "chart_type": "line",
            "scale_mode": "log",
            "indicators": [{"uid": "bb-3", "id": "bb"}],
        },
    ],
}

DEFAULT_CHART: dict[str, Any] = {
    "interval": "1h",
    "chart_type": "candles",
    "scale_mode": "normal",
    "indicators": [{"uid": "sma-1", "id": "sma", "params": {"length": 50}}],
}

#: A template's items: every param, as the registry gives them (with one changed), its version.
TEMPLATE_ITEMS: list[dict[str, Any]] = [
    {"id": "ema", "params": {"length": 20}, "styles": {"ma": STYLE}},
    {"id": "rsi", "params": {"length": 9}, "pane_stretch": 2, "visible": False},
]

MY_INDICATORS: dict[str, Any] = {
    "ema": {"params": {"length": 21}, "styles": {"ma": STYLE}},
    "rsi": {"params": {"length": 9}},
}

#: Swing (1h decisions) with the daily trend as context, and the Position example (weekly).
SWING: dict[str, Any] = {
    "kind": "rules",
    "profile": "swing",
    "indicators": [
        {"id": "ema", "params": {"length": 10}},
        {"id": "ema", "params": {"length": 20}, "interval": "1D"},
    ],
    "long": {
        "entry": [[{"left": {"price": "close"}, "op": "crosses_above",
                    "right": {"indicator": 0, "output": "ma"}},
                   {"left": {"price": "close"}, "op": "gt",
                    "right": {"indicator": 1, "output": "ma"}}]],
        "exit": [[{"left": {"price": "close"}, "op": "crosses_below",
                   "right": {"indicator": 0, "output": "ma"}}]],
    },
}  # fmt: skip

ALERT: dict[str, Any] = {
    "symbol": "AAPL",
    "title": "indicator",
    "trigger": "every",
    "rule": {
        "kind": "indicator",
        "interval": "1h",
        "indicators": [{"id": "ema", "params": {"length": 20}}],
        "condition": {
            "left": {"price": "close"},
            "op": "crosses_above",
            "right": {"indicator": 0, "output": "ma"},
        },
    },
}
NOW = datetime(2026, 12, 9, 15, 0, tzinfo=UTC).timestamp()  # a Wednesday, 10:00 in New York


@pytest.fixture
def client(api: TestClient) -> TestClient:
    return api


def _before(name: str, got: Any) -> Any:
    """The recorded response (``LP8_RECORD=1`` writes it, once, on the code before LP8)."""
    path = FIXTURES / f"lp8_{name}_before.json"
    if os.environ.get("LP8_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def _near(expected: Any) -> Any:
    """``expected`` with every float compared to 1e-12: values computed here (an EMA, a backtest's
    equity) go through the platform's libm (``exp``, ``log``, ``pow``), whose last bit differs
    between Linux, where they were recorded, and Windows (LP7's lesson)."""
    if isinstance(expected, float):
        return pytest.approx(expected, rel=1e-12, abs=1e-12)
    if isinstance(expected, dict):
        return {k: _near(v) for k, v in expected.items()}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(expected, list):
        return [_near(v) for v in expected]  # pyright: ignore[reportUnknownVariableType]
    return expected


def _no_interval(indicators: list[dict[str, Any]]) -> None:
    """LP8's new field: left out (null) on an indicator saved before it; an alert's indicator has
    had it, null, since B0 (dropped, to compare the rest)."""
    for indicator in indicators:
        assert indicator.pop("interval", None) is None


def test_a_saved_layout_reads_as_before(client: TestClient) -> None:
    saved = client.put("/api/layouts/lp8", json=LAYOUT)
    assert saved.status_code == 200, saved.text
    got = {k: v for k, v in client.get("/api/layouts/lp8").json().items() if k != "updated_at"}
    for chart in got["charts"]:
        _no_interval(chart["indicators"])
    assert got == _before("layout", got)


def test_the_default_chart_and_my_defaults_read_as_before(client: TestClient) -> None:
    doc = AppSettings().model_dump(mode="json")
    doc["chart"]["default_chart"] = DEFAULT_CHART
    doc["my_defaults"]["indicators"] = MY_INDICATORS
    saved = client.put("/api/settings", json={"revision": 0, "settings": doc})
    assert saved.status_code == 200, saved.text
    settings = client.get("/api/settings").json()["settings"]
    got = {"chart": settings["chart"], "my_indicators": settings["my_defaults"]["indicators"]}
    _no_interval(got["chart"]["default_chart"]["indicators"])
    _no_interval(list(got["my_indicators"].values()))
    assert got == _before("settings", got)


def test_a_template_reads_as_before(client: TestClient) -> None:
    registry = {s["id"]: s for s in client.get("/api/indicators").json()}
    items = [
        {
            **item,
            "version": registry[item["id"]]["version"],
            "params": {p["name"]: p["default"] for p in registry[item["id"]]["params"]}
            | item["params"],
        }
        for item in TEMPLATE_ITEMS
    ]
    saved = client.put("/api/templates/LP8", json={"revision": 0, "items": items})
    assert saved.status_code == 200, saved.text
    got = [
        {k: v for k, v in t.items() if k != "updated_at"}
        for t in client.get("/api/templates").json()["templates"]
    ]
    for template in got:
        _no_interval(template["items"])
    assert got == _before("template", got)


def test_an_indicator_computes_as_before(client: TestClient) -> None:
    got: dict[str, Any] = {}
    for interval, start in (("1D", 1_700_000_000), ("1h", 1_745_000_000)):
        for indicator, params in (("ema", {"length": 20}), ("rsi", {})):
            response = client.post(
                "/api/indicators/compute",
                json={
                    "symbol": "AAPL",
                    "interval": interval,
                    "id": indicator,
                    "params": params,
                    "start": start,
                },
            )
            assert response.status_code == 200, response.text
            got[f"{indicator}|{interval}"] = response.json()
    assert got == _near(_before("compute", got))


def _example(client: TestClient) -> dict[str, Any]:
    examples = client.get("/api/strategies").json()["examples"]
    name = "Example: MA 20/50 cross with the weekly trend"
    return next(e["strategy"] for e in examples if e["name"] == name)


def test_a_backtest_with_a_context_interval_runs_as_before(client: TestClient) -> None:
    got: dict[str, Any] = {}
    for name, strategy in (("swing", SWING), ("position", _example(client))):
        response = client.post("/api/backtest", json={"symbol": "AAPL", "strategy": strategy})
        assert response.status_code == 200, response.text
        body = response.json()
        got[name] = {k: body[k] for k in ("interval", "bars", "time", "equity", "strategy")}
        got[name]["trades"] = body["trades"]
    assert got["swing"]["strategy"]["trades"] > 0
    assert got["position"]["strategy"]["trades"] > 0
    assert got == _near(_before("backtest", got))


def test_an_indicator_alert_reads_as_before(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = cast(AlertService, cast(FastAPI, client.app).state.alerts)
    count = itertools.count()
    monkeypatch.setattr(alerts_module.uuid, "uuid4", lambda: uuid.UUID(int=next(count)))
    service._clock = lambda: NOW  # pyright: ignore[reportPrivateUsage]
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    made = client.post("/api/alerts", json=ALERT)
    assert made.status_code == 201, made.text
    service._check()  # pyright: ignore[reportPrivateUsage]
    got = client.get("/api/alerts").json()
    for alert in got["alerts"]:
        _no_interval(alert["rule"].get("indicators", []))
        # NT1's fields: the alert's own Telegram switch (unset) and Alert my plan's mark.
        assert (alert.pop("telegram"), alert.pop("plan")) == (None, False)
    for fired in got["log"]:
        assert fired.pop("kind") == "indicator"  # NT1: its channels
    assert got == _near(_before("alert", got))
