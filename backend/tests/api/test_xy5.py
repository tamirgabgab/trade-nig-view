"""XY5 and XY6 through the API (ADR 0177): Ichimoku's drawing offsets, the lagging span refused by
every rule, and the note on a symbol without volume."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.api.test_screens import body, watchlist


def _compute(api: TestClient, symbol: str, indicator: str, **params: object) -> dict[str, object]:
    response = api.post(
        "/api/indicators/compute", json={"symbol": symbol, "id": indicator, "params": params}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_ichimoku_sends_its_offsets_and_causal_values(api: TestClient) -> None:
    body = _compute(api, "AAPL", "ichimoku")
    assert body["offsets"] == {"span_a": 25, "span_b": 25, "chikou": -25}
    assert body["display_shift"] == 0
    outputs = body["outputs"]
    assert isinstance(outputs, dict)
    # the values are on their own bar: the cloud under a bar is the span 25 bars before
    assert outputs["cloud_a"][25:] == outputs["span_a"][:-25]
    assert _compute(api, "AAPL", "ichimoku", displacement=1)["offsets"] == {
        "span_a": 0,
        "span_b": 0,
        "chikou": 0,
    }


def test_the_listing_marks_the_lagging_span_unreadable(api: TestClient) -> None:
    ichimoku = next(i for i in api.get("/api/indicators").json() if i["id"] == "ichimoku")
    readable = {o["name"]: o["readable"] for o in ichimoku["outputs"]}
    assert readable == {
        "tenkan": True,
        "kijun": True,
        "chikou": False,
        "span_a": True,
        "span_b": True,
        "cloud_a": True,
        "cloud_b": True,
    }


def test_a_screen_refuses_the_lagging_span(api: TestClient) -> None:
    def screen(output: str) -> dict[str, object]:
        row = {"left": {"indicator": 0, "output": output}, "op": "gt", "right": {"value": 0}}
        return body([{"rows": [row]}], [{"id": "ichimoku", "params": {}}])

    watchlist(api)
    refused = api.post("/api/screens/run", json=screen("chikou"))
    assert refused.status_code == 422
    assert "chikou" in refused.text
    assert api.post("/api/screens/run", json=screen("cloud_a")).status_code == 200


def test_no_volume_note(api: TestClient) -> None:
    note = _compute(api, "^GSPC", "mfi")["note"]
    assert note == "No volume on SPX: MFI reads volume"
    assert _compute(api, "AAPL", "mfi")["note"] is None
    assert _compute(api, "^GSPC", "rsi")["note"] is None
    assert _compute(api, "^GSPC", "rsi", ma_type="vwma")["note"] == (
        "No volume on SPX: RSI reads volume"
    )
    assert all(v is None for v in _compute(api, "^GSPC", "mfi")["outputs"]["mfi"])  # type: ignore[index]
