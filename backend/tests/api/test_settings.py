"""``/api/settings`` (DEF0, ADR 0119): one document, its defaults, revisions and validation."""

from __future__ import annotations

from typing import Any, cast

from fastapi.testclient import TestClient

from app import display
from app.config import Settings
from app.display import fmt
from app.main import create_app
from app.models.settings import AppSettings
from app.storage.documents import DocumentStore


def put(client: TestClient, revision: int, settings: dict[str, Any]) -> Any:
    return client.put("/api/settings", json={"revision": revision, "settings": settings})


def test_never_saved_reads_every_default(client: TestClient) -> None:
    body = client.get("/api/settings").json()
    assert body["revision"] == 0
    assert body["updated_at"] is None
    assert body["settings"] == AppSettings().model_dump(mode="json")
    # Today's values, so nothing moves on the first day.
    assert body["settings"]["appearance"]["theme"] == "dark"
    assert body["settings"]["dates"]["time_zone"] == "Asia/Jerusalem"
    assert body["settings"]["my_defaults"] == {"risk": None, "setup_history": None}


def test_round_trip_with_revisions(client: TestClient) -> None:
    settings = AppSettings().model_dump(mode="json")
    settings["appearance"]["theme"] = "paper"
    settings["my_defaults"]["risk"] = {"position": 25_000, "side": "short", "level": 0.95}

    saved = put(client, 0, settings)
    assert saved.status_code == 200
    assert saved.json()["revision"] == 1
    read = client.get("/api/settings").json()
    assert read["revision"] == 1
    assert read["settings"] == settings
    assert read["updated_at"] is not None

    # Another window saved meanwhile: this one's old revision is refused.
    assert put(client, 1, settings).json()["revision"] == 2
    stale = put(client, 1, settings)
    assert stale.status_code == 409
    assert stale.json()["code"] == "revision_conflict"


def test_a_missing_section_or_field_reads_its_default(client: TestClient) -> None:
    """An older document (a later round's field not in it yet) is read with the defaults."""
    saved = put(client, 0, {"appearance": {"theme": "light"}})
    assert saved.status_code == 200
    settings = client.get("/api/settings").json()["settings"]
    assert settings["appearance"]["theme"] == "light"
    assert settings["appearance"]["accent"] == "blue"
    assert settings["chart"] == AppSettings().chart.model_dump(mode="json")


def test_values_out_of_range_are_refused(client: TestClient) -> None:
    bad: list[dict[str, Any]] = [
        {"appearance": {"theme": "neon"}},
        {"appearance": {"image_dim": 0.5}},
        {"appearance": {"text_scale": 2}},
        {"chart": {"up_color": "red"}},
        {"chart": {"time_zone": "Mars/Olympus"}},
        {"appearance": {"unknown": True}},
        {"my_defaults": {"risk": {"position": 0, "side": "long", "level": 0.99}}},
        {"my_defaults": {"risk": {"position": 100, "side": "up", "level": 0.99}}},
        {"my_defaults": {"risk": {"position": 100, "side": "long", "level": 0.5}}},
        {"my_defaults": {"backtest": {}}},
    ]
    for settings in bad:
        response = put(client, 0, settings)
        assert response.status_code == 422, settings
    assert client.get("/api/settings").json()["revision"] == 0


def test_delete_forgets_the_document(client: TestClient) -> None:
    assert client.delete("/api/settings?revision=0").status_code == 204  # never saved
    put(client, 0, {"appearance": {"theme": "paper"}})
    assert client.delete("/api/settings?revision=0").status_code == 409  # stale
    assert client.delete("/api/settings?revision=1").status_code == 204
    body = client.get("/api/settings").json()
    assert (body["revision"], body["settings"]["appearance"]["theme"]) == (0, "dark")


def test_the_backend_text_follows_the_saved_numbers(client: TestClient) -> None:
    """DEF1: a save reaches ``app.display.fmt`` at once; a delete puts the defaults back."""
    got = client.get("/api/settings").json()
    settings = got["settings"]
    settings["numbers"]["negative"] = "parens"
    saved = client.put("/api/settings", json={"revision": got["revision"], "settings": settings})
    assert saved.status_code == 200
    assert fmt(-1.9, "percent") == "(1.90%)"
    client.delete("/api/settings", params={"revision": saved.json()["revision"]})
    assert fmt(-1.9, "percent") == "\u22121.90%"


def test_a_restart_reads_the_saved_numbers_and_survives_an_unreadable_document(
    settings: Settings,
) -> None:
    """DEF1: the backend's text follows the saved numbers from the start; a document this version
    cannot read (a newer version's field) leaves the defaults and the app still starts."""
    with TestClient(create_app(settings)) as client:
        doc = AppSettings().model_dump(mode="json")
        doc["numbers"]["negative"] = "parens"
        assert put(client, 0, doc).status_code == 200
    display.use_settings(AppSettings())
    with TestClient(create_app(settings)) as client:
        assert fmt(-1.9, "percent") == "(1.90%)"
        store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
        store.put("app", 1, {**doc, "numbers": {**doc["numbers"], "from_the_future": 1}})
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/health").status_code == 200
        assert fmt(-1.9, "percent") == "\u22121.90%"


def test_a_saved_v1_document_moves_its_time_zone_to_dates(client: TestClient) -> None:
    """DEF2 (schema v2): the time zone moved from ``chart`` to ``dates``; a v1 document keeps it."""
    v1 = AppSettings().model_dump(mode="json")
    del v1["dates"], v1["currency"]
    v1["chart"]["time_zone"] = "America/New_York"
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    store.put("app", 0, {"schema_version": 1, **v1})
    got = client.get("/api/settings").json()["settings"]
    assert got["dates"]["time_zone"] == "America/New_York"
    assert "time_zone" not in got["chart"]
    assert got["currency"] == {"shekel": "₪", "dollar": "$", "place": "before"}


def test_the_backend_text_follows_the_saved_currency(client: TestClient) -> None:
    """DEF2: the shekel's sign and its place reach ``app.display.fmt`` at once."""
    got = client.get("/api/settings").json()
    settings = got["settings"]
    settings["currency"] = {"shekel": "ILS", "dollar": "USD", "place": "before"}
    assert put(client, got["revision"], settings).status_code == 200
    assert fmt(-1234, "money", currency="\u20aa") == "\u2212ILS 1,234.00"
    assert fmt(5, "money", currency="$") == "USD 5.00"
    settings["currency"]["place"] = "after"
    assert put(client, got["revision"] + 1, settings).status_code == 200
    assert fmt(-1234, "money", currency="\u20aa") == "\u22121,234.00 ILS"
