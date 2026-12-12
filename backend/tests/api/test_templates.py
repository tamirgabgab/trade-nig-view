"""``/api/templates`` (LP6, ADR 0155): named sets of indicators, saved, renamed, deleted and
restored; strict on a save, a stale template read with its problems (never applied)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.indicators.catalog import CATALOG
from app.main import create_app
from app.storage import backup
from app.storage.documents import DocumentStore
from tests.api.conftest import E2E_DATA
from tests.conftest import IsolatedSettings


def full(indicator: str, **params: Any) -> dict[str, Any]:
    """Every param of ``indicator``: its defaults with ``params`` over them."""
    return {**{p.name: p.default for p in CATALOG[indicator].params}, **params}


def item(indicator: str, **changes: Any) -> dict[str, Any]:
    params = changes.pop("params", {})
    return {
        "id": indicator,
        "version": CATALOG[indicator].version,
        "params": full(indicator, **params),
        **changes,
    }


RSI = item("rsi", params={"length": 9}, pane_stretch=2.5)
EMA = item(
    "ema",
    params={"length": 50},
    styles={"ma": {"color": "#ff0000", "line_width": 3, "line_style": "dashed"}},
    visible=False,
)


BLACK: dict[str, Any] = {"color": "#000000", "line_width": 1}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def put(client: TestClient, name: str, revision: int, items: list[dict[str, Any]]) -> Any:
    return client.put(f"/api/templates/{name}", json={"revision": revision, "items": items})


def store(client: TestClient) -> DocumentStore:
    return cast("DocumentStore", client.app.state.templates)  # type: ignore[attr-defined]


def listed(client: TestClient) -> dict[str, Any]:
    return {t["name"]: t for t in client.get("/api/templates").json()["templates"]}


def test_save_list_replace_with_revisions(client: TestClient) -> None:
    assert client.get("/api/templates").json() == {"templates": []}
    saved = put(client, "Swing setup", 0, [RSI, EMA])
    assert saved.status_code == 200, saved.text
    doc = saved.json()
    assert doc["name"] == "Swing setup"
    assert doc["revision"] == 1
    assert doc["problems"] == []
    assert doc["items"][0]["params"] == full("rsi", length=9)
    assert doc["items"][0]["pane_stretch"] == 2.5
    assert doc["items"][1]["styles"]["ma"]["line_style"] == "dashed"
    assert doc["items"][1]["visible"] is False

    assert put(client, "Swing setup", 1, [RSI]).json()["revision"] == 2
    assert put(client, "Swing setup", 1, [EMA]).status_code == 409  # stale
    assert put(client, "Swing setup", 0, [EMA]).status_code == 409  # exists: not a create
    assert [i["id"] for i in listed(client)["Swing setup"]["items"]] == ["rsi"]


def test_the_list_is_by_name(client: TestClient) -> None:
    for name in ("b", "C", "a"):
        put(client, name, 0, [RSI])
    names = [t["name"] for t in client.get("/api/templates").json()["templates"]]
    assert names == ["a", "b", "C"]


@pytest.mark.parametrize(
    ("items", "says"),
    [
        ([{**RSI, "id": "nope"}], "nope"),
        ([{**RSI, "version": RSI["version"] + 1}], "version"),
        ([{**RSI, "params": {k: v for k, v in RSI["params"].items() if k != "bb"}}], "bb"),
        ([{**RSI, "params": {**RSI["params"], "colour": 3}}], "colour"),
        ([{**RSI, "params": {**RSI["params"], "length": 0}}], "length"),
        ([{**RSI, "styles": {"nope": BLACK}}], "nope"),
        ([item("macd", styles={"hist": {**BLACK, "line_style": "dotted"}})], "hist"),
    ],
    ids=["unknown", "version", "missing_param", "unknown_param", "range", "output", "dash"],
)  # fmt: skip
def test_a_save_is_strict(client: TestClient, items: list[dict[str, Any]], says: str) -> None:
    response = put(client, "Bad", 0, items)
    assert response.status_code == 422
    assert says in response.json()["detail"]
    assert listed(client) == {}


def test_the_shape_is_checked(client: TestClient) -> None:
    assert put(client, "Empty", 0, []).status_code == 422
    assert put(client, "Many", 0, [RSI] * 21).status_code == 422
    assert put(client, "Twenty", 0, [RSI] * 20).status_code == 200
    assert client.put("/api/templates/x", json={"items": [RSI]}).status_code == 422  # no revision
    assert put(client, "..", 0, [RSI]).status_code in {404, 422}


def test_rename(client: TestClient) -> None:
    put(client, "A", 0, [RSI])
    put(client, "B", 0, [EMA])
    renamed = client.post("/api/templates/A/rename", json={"name": "Swing", "revision": 1})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "Swing"
    assert renamed.json()["revision"] == 2
    assert set(listed(client)) == {"B", "Swing"}
    taken = client.post("/api/templates/Swing/rename", json={"name": "B", "revision": 2})
    assert taken.status_code == 409
    assert "B" in taken.json()["detail"]
    stale = client.post("/api/templates/Swing/rename", json={"name": "C", "revision": 1})
    assert stale.status_code == 409
    gone = client.post("/api/templates/Nope/rename", json={"name": "C", "revision": 1})
    assert gone.status_code == 404
    assert listed(client)["B"]["items"][0]["id"] == "ema"


def test_delete(client: TestClient) -> None:
    put(client, "A", 0, [RSI])
    assert client.delete("/api/templates/A", params={"revision": 2}).status_code == 409
    assert client.delete("/api/templates/A", params={"revision": 1}).status_code == 204
    assert client.delete("/api/templates/A", params={"revision": 1}).status_code == 404
    assert listed(client) == {}


def test_a_stale_template_is_read_with_its_problems(client: TestClient) -> None:
    """Written straight to the store, as a registry change would leave it."""
    stale = [
        {**RSI, "version": 0},
        {**EMA, "id": "gone"},
        {**RSI, "params": {**RSI["params"], "colour": 1}},
        {**RSI, "params": {k: v for k, v in RSI["params"].items() if k != "bb"}},
        {**RSI, "params": {**RSI["params"], "length": 0}},
        {**RSI, "styles": {"old": {"color": "#000000", "line_width": 1, "visible": True}}},
    ]
    store(client).put("Old", 0, {"schema_version": 1, "items": stale})
    store(client).put("Fine", 0, {"schema_version": 1, "items": [RSI]})
    got = listed(client)
    assert got["Fine"]["problems"] == []
    problems = got["Old"]["problems"]
    assert len(problems) == 6, problems
    assert "saved with version 0" in problems[0]
    assert "gone" in problems[1]
    assert "colour" in problems[2]
    assert "bb" in problems[3]
    assert "length" in problems[4]
    assert "old" in problems[5]
    # A stale template is kept as it is: nothing is "fixed" on a read.
    assert got["Old"]["items"][0]["version"] == 0


def test_import_merges_by_name_and_keeps_a_stale_template(client: TestClient) -> None:
    put(client, "Keep", 0, [RSI])
    put(client, "Swap", 0, [RSI])
    stale = {**EMA, "version": 0}
    body = {
        "templates": [
            {"name": "Swap", "items": [EMA]},
            {"name": "New", "items": [stale]},
        ]
    }
    imported = client.post("/api/templates/import", json=body)
    assert imported.status_code == 200, imported.text
    got = listed(client)
    assert set(got) == {"Keep", "New", "Swap"}
    assert [i["id"] for i in got["Swap"]["items"]] == ["ema"]
    assert got["Swap"]["revision"] == 2
    assert got["Keep"]["revision"] == 1
    assert got["New"]["problems"] != []
    assert imported.json() == client.get("/api/templates").json()


def test_import_checks_the_shape(client: TestClient) -> None:
    bad = {"templates": [{"name": "X", "items": [{**RSI, "styles": {"rsi": {"color": "red"}}}]}]}
    assert client.post("/api/templates/import", json=bad).status_code == 422
    empty: dict[str, Any] = {"templates": [{"name": "X", "items": []}]}
    assert client.post("/api/templates/import", json=empty).status_code == 422
    assert listed(client) == {}


def test_the_backup_holds_the_templates(tmp_path: Path) -> None:
    """Saved, backed up with ``app.db``, restored into another data folder: there again."""

    def app_at(data: Path) -> TestClient:
        settings = IsolatedSettings(
            offline=True,
            chartlab_data_dir=data,
            universe_file=E2E_DATA / "universe.toml",
            fixtures_dir=E2E_DATA,
            research_dir=E2E_DATA / "research",
        )
        return TestClient(create_app(settings))

    now = datetime(2026, 12, 12, 12, tzinfo=UTC)
    with app_at(tmp_path / "one") as one:
        assert put(one, "Swing setup", 0, [RSI, EMA]).status_code == 200
        before = one.get("/api/templates").json()
    copy = backup.take(tmp_path / "one" / "app.db", tmp_path / "backups", "app", now)
    (tmp_path / "two").mkdir()
    backup.restore(copy.path, tmp_path / "two", now)
    with app_at(tmp_path / "two") as two:
        assert two.get("/api/templates").json() == before


def test_the_settings_export_round_trip(client: TestClient, tmp_path: Path) -> None:
    """The export file's ``templates`` (each template's name and items) imported elsewhere."""
    put(client, "Swing setup", 0, [RSI, EMA])
    put(client, "Trend", 0, [EMA])
    exported = [
        {"name": t["name"], "items": t["items"]}
        for t in client.get("/api/templates").json()["templates"]
    ]
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "other",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
        research_dir=E2E_DATA / "research",
    )
    with TestClient(create_app(settings)) as other:
        other.post("/api/templates/import", json={"templates": exported})
        again = [
            {"name": t["name"], "items": t["items"]}
            for t in other.get("/api/templates").json()["templates"]
        ]
    assert again == exported
