from __future__ import annotations

from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import TypeAdapter, ValidationError

from app.models.layouts import DocumentName, saveable_name
from app.storage.documents import DocumentStore

BB: dict[str, Any] = {
    "uid": "i1",
    "id": "bb",
    "params": {"length": 30.0},
    "styles": {"basis": {"color": "#FF9800", "line_width": 2}},
}
CHART: dict[str, Any] = {
    "symbol": "idx",
    "interval": "1D",
    "chart_type": "candles",
    "scale_mode": "log",
    "indicators": [BB, {"uid": "i2", "id": "rsi", "visible": False, "pane_stretch": 25}],
    "visible_range": {"from": "2026-01-02", "to": "2026-03-31"},
}


def put(client: TestClient, name: str, revision: int, **changes: Any) -> Any:
    """Save a one-chart layout: ``CHART`` with ``changes``."""
    body = {"revision": revision, "charts": [{**CHART, **changes}]}
    return client.put(f"/api/layouts/{name}", json=body)


def test_round_trip_with_revisions(client: TestClient) -> None:
    assert client.get("/api/layouts").json() == {"layouts": []}

    saved = put(client, "My setup", 0)
    assert saved.status_code == 200
    doc = saved.json()
    assert (doc["name"], doc["revision"], doc["schema_version"]) == ("My setup", 1, 2)
    assert (doc["grid"], doc["active"]) == ("1x1", 0)
    assert doc["sync"] == {"symbol": False, "interval": False, "crosshair": True, "time": True}
    chart = doc["charts"][0]
    assert chart["symbol"] == "^IDX"  # canonical
    assert chart["indicators"][0]["params"] == {"length": 30}  # coerced to the param's type
    assert chart["visible_range"] == {"from": "2026-01-02", "to": "2026-03-31"}
    assert (chart["auto_scale"], chart["adjusted"]) == (True, True)
    assert chart["compare"] == []

    again = client.get("/api/layouts/My%20setup").json()
    assert again == doc

    second = put(client, "My setup", 1, interval="1h").json()
    assert (second["revision"], second["charts"][0]["interval"]) == (2, "1h")
    summary = client.get("/api/layouts").json()["layouts"]
    assert summary == [
        {
            "name": "My setup",
            "revision": 2,
            "updated_at": second["updated_at"],
            "symbol": "^IDX",
            "interval": "1h",
            "grid": "1x1",
        }
    ]


def test_the_room_right_of_the_newest_bar_is_kept(client: TestClient) -> None:
    span = {"from": "2026-01-02", "to": "2026-03-31"}
    assert put(client, "R", 0).json()["charts"][0]["visible_range"] == span  # as before QW7-9
    put(client, "R", 1, visible_range={**span, "ahead": 12})
    chart = client.get("/api/layouts/R").json()["charts"][0]
    assert chart["visible_range"] == {**span, "ahead": 12}
    assert put(client, "R", 2, visible_range={**span, "ahead": -1}).status_code == 422


def test_stale_revision_is_a_409_problem(client: TestClient) -> None:
    put(client, "A", 0)
    response = put(client, "A", 0)
    assert response.status_code == 409
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "revision_conflict"


def test_missing_layout_is_a_404(client: TestClient) -> None:
    response = client.get("/api/layouts/Nope")
    assert response.status_code == 404
    assert response.json()["code"] == "layout_not_found"


def test_delete(client: TestClient) -> None:
    assert client.delete("/api/layouts/A", params={"revision": 1}).json()["code"] == (
        "layout_not_found"
    )
    put(client, "A", 0)
    assert client.delete("/api/layouts/A", params={"revision": 2}).status_code == 409
    response = client.delete("/api/layouts/A", params={"revision": 1})
    assert response.status_code == 204
    assert client.get("/api/layouts/A").status_code == 404


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"symbol": "NOPE"}, "invalid_layout"),
        ({"indicators": [{**BB, "id": "nope"}]}, "invalid_layout"),
        ({"indicators": [{**BB, "params": {"length": 0}}]}, "invalid_params"),
        ({"indicators": [{**BB, "params": {"nope": 1}}]}, "invalid_params"),
        (
            {"indicators": [{**BB, "styles": {"nope": {"color": "#000000", "line_width": 1}}}]},
            "invalid_layout",
        ),
        ({"indicators": [BB, BB]}, "validation_error"),
        (
            {"indicators": [{**BB, "styles": {"basis": {"color": "red", "line_width": 1}}}]},
            "validation_error",
        ),
        ({"indicators": [{**BB, "pane_stretch": 0}]}, "validation_error"),
        ({"chart_type": "renko"}, "validation_error"),
        ({"line_source": "hl2"}, "validation_error"),
        ({"interval": "7m"}, "validation_error"),
        ({"extra": 1}, "validation_error"),
        ({"compare": ["a", "b", "c", "d"]}, "validation_error"),
        ({"equity_compare": {"discount": 60}}, "validation_error"),
        ({"equity_compare": {"unknown": 1}}, "validation_error"),
    ],
)
def test_invalid_layouts_are_422(client: TestClient, changes: dict[str, Any], code: str) -> None:
    response = put(client, "A", 0, **changes)
    assert response.status_code == 422
    assert response.json()["code"] == code
    assert client.get("/api/layouts").json() == {"layouts": []}


@pytest.mark.parametrize("name", ["%20%20", "a%01b", "x" * 61])
def test_bad_names_are_422(client: TestClient, name: str) -> None:
    assert put(client, name, 0).status_code == 422


def test_names_are_stripped(client: TestClient) -> None:
    assert put(client, "%20Main%20", 0).json()["name"] == "Main"
    assert client.get("/api/layouts/Main").status_code == 200


@pytest.mark.parametrize("name", [".", "..", " ... "])
def test_names_of_only_dots_are_refused(name: str) -> None:
    # A URL path cannot carry them (the browser collapses "." and ".."), so test the type itself.
    with pytest.raises(ValidationError, match="only dots"):
        TypeAdapter(DocumentName).validate_python(name)


@pytest.mark.parametrize(
    ("name", "saved"),
    [
        ("RSI 30/70", "RSI 30-70"),
        ("RSI\tcross", "RSI-cross"),
        ("...", "Strategy"),
        ("  ", "Strategy"),
        ("a\x00b/" + "x" * 80, "a-b-" + "x" * 56),
    ],
)
def test_a_name_from_claude_is_made_saveable(name: str, saved: str) -> None:
    # Only "/" was replaced: a tab or a name of dots from Claude could not be saved (V4 review).
    assert saveable_name(name, "Strategy") == saved
    TypeAdapter(DocumentName).validate_python(saved)


def test_compare_symbols_are_canonical_unique_and_not_the_chart(client: TestClient) -> None:
    doc = put(client, "C", 0, compare=["idx", "^IDX"]).json()
    assert doc["charts"][0]["compare"] == []  # the chart's own symbol, once canonical, is dropped
    universe = client.get("/api/symbols").json()
    others = [s["symbol"] for s in universe if s["symbol"] != "^IDX"][:2]
    doc = put(client, "C", 1, compare=[others[0], "gone", others[1]]).json()
    assert doc["charts"][0]["compare"] == others  # a symbol not in the universe is dropped
    doc = put(client, "C", 2, compare=[others[0], others[0]]).json()
    assert doc["charts"][0]["compare"] == others[:1]


def test_the_equity_compare_panel_is_saved_with_the_chart(client: TestClient) -> None:
    assert put(client, "E", 0).json()["charts"][0]["equity_compare"] is None
    doc = put(client, "E", 1, equity_compare={"time": 1_700_000_000, "unit": "money"}).json()
    saved = doc["charts"][0]["equity_compare"]
    assert (saved["time"], saved["unit"], saved["discount"], saved["net"]) == (
        1_700_000_000,
        "money",
        15.0,
        True,
    )  # the fields not sent take their defaults


def test_the_line_source_is_saved_with_the_chart(client: TestClient) -> None:
    assert put(client, "L", 0).json()["charts"][0]["line_source"] == "close"  # older layouts
    assert put(client, "L", 1, line_source="high").json()["charts"][0]["line_source"] == "high"


def four_charts(client: TestClient) -> list[dict[str, Any]]:
    symbols = [s["symbol"] for s in client.get("/api/symbols").json()]  # three of them
    return [{**CHART, "symbol": symbols[i % len(symbols)], "indicators": []} for i in range(4)]


def test_a_chart_s_own_background_is_saved_and_left_out_when_it_has_none(
    client: TestClient,
) -> None:
    # None: the key is not written, so a layout saved before ER5 reads byte for byte.
    assert "backdrop" not in put(client, "B", 0).json()["charts"][0]
    doc = put(client, "B", 1, backdrop="topo").json()
    assert doc["charts"][0]["backdrop"] == "topo"
    assert client.get("/api/layouts/B").json()["charts"][0]["backdrop"] == "topo"
    assert "backdrop" not in put(client, "B", 2, backdrop=None).json()["charts"][0]
    problem = put(client, "B", 3, backdrop="neon").json()
    assert problem["code"] == "validation_error"


def test_the_periods_over_a_chart_are_saved_and_left_out_when_it_has_none(
    client: TestClient,
) -> None:
    assert "periods" not in put(client, "P", 0).json()["charts"][0]  # as saved before WV2
    periods = [
        {"start": "2025-01-01", "end": "2025-12-31", "over": "2026-01-01"},
        {"start": 1_700_000_000, "end": None, "over": 1_710_000_000},
    ]
    assert put(client, "P", 1, periods=periods).json()["charts"][0]["periods"] == periods
    assert client.get("/api/layouts/P").json()["charts"][0]["periods"] == periods
    assert "periods" not in put(client, "P", 2, periods=[]).json()["charts"][0]
    for bad in ([*periods, periods[0]], [{**periods[0], "start": "soon"}]):
        assert put(client, "P", 3, periods=bad).json()["code"] == "validation_error"


def test_four_charts_hidden_ones_kept_and_the_summary_names_the_active(
    client: TestClient,
) -> None:
    charts = four_charts(client)
    charts[2]["indicators"] = [BB]
    body = {
        "revision": 0,
        "grid": "2x2",
        "active": 2,
        "sync": {"symbol": True, "interval": False, "crosshair": False, "time": True},
        "charts": charts,
    }
    doc = client.put("/api/layouts/Four", json=body).json()
    assert [c["symbol"] for c in doc["charts"]] == [c["symbol"] for c in charts]
    assert doc["charts"][2]["indicators"][0]["params"] == {"length": 30}
    assert doc["sync"] == body["sync"]
    summary = client.get("/api/layouts").json()["layouts"][0]
    assert (summary["symbol"], summary["grid"]) == (charts[2]["symbol"], "2x2")

    # Back to one chart: the other three stay in the file.
    one = {**body, "revision": 1, "grid": "1x1", "active": 0}
    doc = client.put("/api/layouts/Four", json=one).json()
    assert (doc["grid"], len(doc["charts"])) == ("1x1", 4)


@pytest.mark.parametrize(
    ("grid", "active", "count"),
    [("2x2", 0, 3), ("1x2", 2, 4), ("1x1", 1, 2), ("1x1", 0, 5), ("3x3", 0, 1), ("1x1", 0, 0)],
)
def test_the_grid_shows_charts_the_layout_has(
    client: TestClient, grid: str, active: int, count: int
) -> None:
    charts = (four_charts(client) * 2)[:count]
    body = {"revision": 0, "grid": grid, "active": active, "charts": charts}
    response = client.put("/api/layouts/G", json=body)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_an_unknown_symbol_in_a_shown_chart_is_a_422(client: TestClient) -> None:
    charts = four_charts(client)
    charts[1]["symbol"] = "NOPE"
    body = {"revision": 0, "grid": "1x2", "charts": charts}
    assert client.put("/api/layouts/G", json=body).json()["code"] == "invalid_layout"


def test_a_hidden_chart_whose_symbol_left_the_universe_is_dropped(client: TestClient) -> None:
    # A deleted synthetic symbol leaves the layouts as they are: they must stay savable.
    charts = four_charts(client)
    charts[2]["symbol"] = "NOPE"
    body = {"revision": 0, "grid": "1x2", "charts": charts}
    doc = client.put("/api/layouts/G", json=body).json()
    assert [c["symbol"] for c in doc["charts"]] == [charts[i]["symbol"] for i in (0, 1, 3)]


def test_a_v1_body_is_one_chart(client: TestClient) -> None:
    # A tab still running the previous app version saves the v1 shape.
    doc = client.put("/api/layouts/Old", json={**CHART, "revision": 0}).json()
    assert (doc["schema_version"], doc["grid"], doc["active"]) == (2, "1x1", 0)
    assert doc["charts"][0]["symbol"] == "^IDX"
    assert doc["charts"][0]["indicators"][1]["pane_stretch"] == 25


def test_a_stored_v1_document_is_read_as_v2(client: TestClient) -> None:
    store = cast("DocumentStore", cast("FastAPI", client.app).state.layouts)
    v1: dict[str, object] = {"schema_version": 1, **CHART, "symbol": "^IDX", "compare": []}
    store.put("Stored", 0, v1)
    doc = client.get("/api/layouts/Stored").json()
    assert doc["schema_version"] == 2
    assert doc["charts"] == [
        client.put("/api/layouts/Fresh", json={**CHART, "revision": 0}).json()["charts"][0]
    ]
    assert client.get("/api/layouts").json()["layouts"][0]["grid"] == "1x1"
