"""``/api/settings`` (DEF0, ADR 0119): one document, its defaults, revisions and validation."""

from __future__ import annotations

from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app import display
from app.config import REPO_ROOT, Settings
from app.data.universe import Universe
from app.display import fmt
from app.main import create_app
from app.models.settings import AppSettings, Currency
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
    assert body["settings"]["my_defaults"] == {
        "risk": None,
        "trade_plan": None,
        "setup_history": None,
        "exits": None,
        "indicators": {},
        "drawings": {},
    }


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
    assert settings["appearance"]["accent"] == "theme"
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
    del v1["dates"], v1["currency"], v1["general"]
    v1["chart"]["time_zone"] = "America/New_York"
    v1["appearance"]["heatmap"] = False  # a v1/v2 document's heatmap was on/off
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    store.put("app", 0, {"schema_version": 1, **v1})
    got = client.get("/api/settings").json()["settings"]
    assert got["dates"]["time_zone"] == "America/New_York"
    assert "time_zone" not in got["chart"]
    assert got["currency"] == Currency().model_dump(mode="json")
    assert got["appearance"]["heatmap"] == "off"  # and v3 (DEF3) moved it on


def test_a_saved_v2_document_reads_its_heatmap_as_a_strength(client: TestClient) -> None:
    """DEF3 (schema v3): on is "normal", off is "off"; the new sections read their defaults."""
    v2 = AppSettings().model_dump(mode="json")
    del v2["general"]
    v2["appearance"] = {"theme": "paper", "heatmap": True}
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    store.put("app", 0, {"schema_version": 2, **v2})
    got = client.get("/api/settings").json()["settings"]
    assert got["appearance"]["heatmap"] == "normal"
    assert got["appearance"]["theme"] == "paper"
    assert got["general"] == AppSettings().general.model_dump(mode="json")


def test_a_saved_v3_blue_accent_becomes_the_themes_own(client: TestClient) -> None:
    """ER3 (schema v4): a saved blue (the old default, never told from a pick) reads as the theme's
    own; another accent stays; Follow Windows reads off, with Light by day and Dark at night."""
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    for saved, read in (("blue", "theme"), ("teal", "teal")):
        v3 = AppSettings().model_dump(mode="json")
        v3["appearance"] = {"theme": "amber", "accent": saved}
        store.put("app", store.revision("app"), {"schema_version": 3, **v3})
        got = client.get("/api/settings").json()["settings"]["appearance"]
        assert (got["theme"], got["accent"]) == ("amber", read)
        assert (got["follow_system"], got["day_theme"], got["night_theme"]) == (
            False,
            "light",
            "dark",
        )


def test_a_saved_v4_rate_of_zero_becomes_the_new_two_percent(client: TestClient) -> None:
    """BT1 (schema v5): a saved 0 (the old default, never told from a pick) reads as 2%, paid on
    idle cash; a rate the user picked stays."""
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    for saved, read in ((0, 2), (4.5, 4.5)):
        v4 = AppSettings().model_dump(mode="json")
        v4["calculations"] = {"risk_free_pct": saved, "min_trades": 40}
        store.put("app", store.revision("app"), {"schema_version": 4, **v4})
        got = client.get("/api/settings").json()["settings"]["calculations"]
        assert (got["risk_free_pct"], got["cash_interest"], got["min_trades"]) == (read, True, 40)
        assert got["risk_fall_pct"] == 50


def test_a_saved_v5_start_tab_moves_to_the_agents_home_once(client: TestClient) -> None:
    """BT5 (schema v6): Stages is in Home and the research agent left Sectors, so a document that
    names them still reads; Recommendations (the old default) becomes Home, and stays when picked
    again."""
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    for agents, sectors, read in (
        ("recommendations", "agent", ("home", "returns")),
        ("stages", "map", ("home", "map")),
        ("accounts", "last", ("accounts", "last")),
    ):
        v5 = AppSettings().model_dump(mode="json")
        v5["general"]["start_tabs"] = {"research": sectors, "planner": "home", "agents": agents}
        store.put("app", store.revision("app"), {"schema_version": 5, **v5})
        got = client.get("/api/settings")
        assert got.status_code == 200, got.text
        tabs = got.json()["settings"]["general"]["start_tabs"]
        assert (tabs["agents"], tabs["research"], tabs["planner"]) == (*read, "home")
    settings = client.get("/api/settings").json()
    settings["settings"]["general"]["start_tabs"]["agents"] = "recommendations"
    body = {"revision": settings["revision"], "settings": settings["settings"]}
    saved = client.put("/api/settings", json=body).json()
    assert saved["settings"]["general"]["start_tabs"]["agents"] == "recommendations"
    again = client.get("/api/settings").json()["settings"]
    assert again["general"]["start_tabs"]["agents"] == "recommendations"


def test_a_saved_v6_thirty_days_of_notifications_become_a_year_once(client: TestClient) -> None:
    """WV6 (schema v7): a saved 30 (the old default, never told from a pick) reads as 365, which a
    day's page needs; another pick stays, and so does a 30 picked again."""
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    for saved, read in ((30, 365), (90, 90)):
        v6 = AppSettings().model_dump(mode="json")
        v6["notifications"]["inbox_days"] = saved
        store.put("app", store.revision("app"), {"schema_version": 6, **v6})
        got = client.get("/api/settings").json()
        assert got["settings"]["notifications"]["inbox_days"] == read
    got["settings"]["notifications"]["inbox_days"] = 30
    body = {"revision": got["revision"], "settings": got["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200
    again = client.get("/api/settings").json()["settings"]
    assert again["notifications"]["inbox_days"] == 30


@pytest.mark.parametrize(
    ("now", "following", "read"),
    [
        (700_000, None, {"2026": 700_000}),  # 2027 keeps it until another is typed
        (700_000, 0, {"2026": 700_000, "2028": 0}),  # an income of nothing was an answer there
        (0, None, {}),  # "not counted"
        (0, 300_000, {"2028": 300_000}),
    ],
)
def test_the_one_yearly_income_becomes_2026s_once(
    client: TestClient, now: float, following: float | None, read: dict[str, float]
) -> None:
    """TX5 (schema v8): the income was typed for 2026, and next year's, a field of 2027, for 2028.
    Nothing else of the document moves, and what is typed after is kept."""
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    v7 = AppSettings().model_dump(mode="json")
    v7["portfolio"] |= {"max_fee_pct": 2.5, "wait_rate_pct": 4}
    del v7["portfolio"]["incomes_ils"]
    old = {"yearly_income_ils": now, "next_income_ils": following}
    saved = {**v7, "portfolio": {**v7["portfolio"], **old}}
    store.put("app", 0, {"schema_version": 7, **saved})
    got = client.get("/api/settings").json()
    want = {**v7, "portfolio": {**v7["portfolio"], "incomes_ils": read}}
    assert got["settings"] == want
    got["settings"]["portfolio"]["incomes_ils"]["2027"] = 800_000
    body = {"revision": got["revision"], "settings": got["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200
    again = client.get("/api/settings").json()["settings"]
    assert again["portfolio"]["incomes_ils"] == {**read, "2027": 800_000}


@pytest.mark.parametrize(
    ("saved", "read"),
    [
        (["news", "today", "calendar"], ["news", "today", "portfolio", "calendar"]),
        (["news"], ["news", "portfolio"]),
        ([], ["portfolio"]),
        (["portfolio", "today"], ["portfolio", "today"]),  # pinned already: where it is
    ],
)
def test_portfolio_is_pinned_to_a_saved_rail_once(
    client: TestClient, saved: list[str], read: list[str]
) -> None:
    """DP1 (schema v9): Portfolio joins a saved rail after Today; unpinned after, it stays out."""
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    v8 = AppSettings().model_dump(mode="json")
    v8["general"]["rail"] = {"names": True, "pinned": saved}
    store.put("app", 0, {"schema_version": 8, **v8})
    got = client.get("/api/settings").json()
    want = {**v8, "general": {**v8["general"], "rail": {"names": True, "pinned": read}}}
    assert got["settings"] == want
    got["settings"]["general"]["rail"]["pinned"] = ["news"]
    body = {"revision": got["revision"], "settings": got["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200
    again = client.get("/api/settings").json()["settings"]
    assert again["general"]["rail"]["pinned"] == ["news"]


def test_an_income_is_of_a_year_the_tax_tables_have(client: TestClient) -> None:
    for wrong in ({"2021": 1}, {"2026": -1}, {"2101": 1}, {"now": 1}):
        body = {"revision": 0, "settings": {"portfolio": {"incomes_ils": wrong}}}
        assert client.put("/api/settings", json=body).status_code == 422


def test_follow_windows_takes_a_preset_of_its_family(client: TestClient) -> None:
    """ER3: the day's preset is a light one and the night's a dark one."""
    for field, wrong in (("day_theme", "midnight"), ("night_theme", "paper")):
        body = {"revision": 0, "settings": {"appearance": {field: wrong}}}
        assert client.put("/api/settings", json=body).status_code == 422
    body = {
        "revision": 0,
        "settings": {
            "appearance": {"theme": "black", "follow_system": True, "night_theme": "contrast"}
        },
    }
    assert client.put("/api/settings", json=body).status_code == 200


def test_my_colors_keep_the_pair_and_a_document_from_before_reads_as_it_was(
    client: TestClient,
) -> None:
    """QW1: a document saved before the fields reads with none picked and its own pair; My colors
    keeps the two colours; a value that is not a colour is refused."""
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    before = AppSettings().model_dump(mode="json")
    before["appearance"] = {"theme": "black", "pnl": "blue_orange"}
    store.put("app", store.revision("app"), {"schema_version": 4, **before})
    got = client.get("/api/settings").json()
    a = got["settings"]["appearance"]
    assert (a["theme"], a["pnl"], a["gain_color"], a["loss_color"]) == (
        "black",
        "blue_orange",
        None,
        None,
    )
    mine = {"pnl": "my_colors", "gain_color": "#3366ff", "loss_color": None}
    body = {"revision": got["revision"], "settings": {"appearance": mine}}
    assert client.put("/api/settings", json=body).status_code == 200
    saved = client.get("/api/settings").json()
    assert saved["settings"]["appearance"].items() >= mine.items()
    body = {
        "revision": saved["revision"],
        "settings": {"appearance": {**mine, "gain_color": "red; x"}},
    }
    assert client.put("/api/settings", json=body).status_code == 422


def test_the_interface_defaults_are_todays(client: TestClient) -> None:
    """DEF3: every new field's default is the look and behaviour from before it."""
    body = client.get("/api/settings").json()["settings"]
    general = body["general"]
    assert general["start_view"] == "chart"
    assert general["start_tabs"] == {
        "research": "returns",
        "planner": "market",
        "agents": "home",
    }
    assert (general["start_symbol"], general["start_interval"]) == ("AAPL", "1D")
    assert general["restore_session"]
    assert general["agents_newest"]
    assert (general["confirm"], general["toast_seconds"]) == ("bulk", 5)
    assert not any(v for k, v in general["sounds"].items() if k != "volume")
    assert general["notify"] == {"alerts": True, "accounts": True, "board": True, "runs": False}
    a = body["appearance"]
    assert (a["density"], a["motion"], a["pnl"], a["focus"]) == (
        "compact",
        "system",
        "green_red",
        "thin",
    )
    assert (a["font"], a["number_font"], a["chart_text"], a["text_scale"]) == (
        "system",
        "text",
        None,
        1,
    )
    assert (a["correlation"], a["tone"], a["heatmap"]) == ("blue_orange", "normal", "normal")


def test_the_interface_fields_are_checked(client: TestClient) -> None:
    """DEF3: a text size, a toast, a chart text or a volume outside their choices is a 422."""
    got = client.get("/api/settings").json()
    for section, field, bad in [
        ("appearance", "text_scale", 1.5),
        ("appearance", "chart_text", 9),
        ("appearance", "pnl", "red_green"),
        ("general", "toast_seconds", 4),
        ("general", "start_interval", "3D"),
        ("general", "start_symbol", ""),
    ]:
        settings = AppSettings().model_dump(mode="json")
        settings[section][field] = bad
        assert put(client, got["revision"], settings).status_code == 422, field
    settings = AppSettings().model_dump(mode="json")
    settings["general"]["sounds"]["volume"] = 101
    assert put(client, got["revision"], settings).status_code == 422
    settings = AppSettings().model_dump(mode="json")
    settings["general"]["toast_seconds"] = None
    settings["appearance"]["text_scale"] = 1.4
    assert put(client, got["revision"], settings).status_code == 200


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


def test_a_v3_document_without_the_chart_defaults_reads_today(client: TestClient) -> None:
    """DEF4 adds fields with today's values, no migration: a document saved before reads them."""
    saved = put(client, 0, {"chart": {"up_color": "#112233", "volume": False}})
    assert saved.status_code == 200
    chart = client.get("/api/settings").json()["settings"]["chart"]
    assert chart["up_color"] == "#112233"
    assert chart["volume"] is False
    assert chart["grid"] == "both"
    assert chart["crosshair"] == "free"
    assert chart["legend"] == "both"
    assert chart["bars_at_open"] == 150
    assert chart["right_margin"] == 5
    assert chart["session_breaks"] is False
    assert chart["countdown"] is False
    assert chart["navigator"] is True  # UT8: on by default
    assert chart["lane_style"] == "wave"  # LK9b
    assert (chart["extended"], chart["adjusted"]) == (False, True)
    assert chart["split"] == {"columns": 500, "rows": 500}
    assert chart["small_chart"] == {"width": 600, "height": 420}
    assert chart["default_chart"] is None
    # LP2's markers: the calendar's and the journal's on, the paper accounts' off; XY16's real
    # trades on, every account shown; QW3's alert lines on.
    assert chart["marks"] == {"earnings": True, "dividends": True, "splits": True,
                              "half_days": True, "journal": True, "paper": False,
                              "ledger": True, "ledger_off": [], "alerts": True}  # fmt: skip


DEFAULT_CHART = {
    "interval": "1h",
    "chart_type": "line",
    "line_source": "high",
    "scale_mode": "log",
    "indicators": [
        {
            "uid": "rsi-3",
            "id": "rsi",
            "params": {"length": 9, "bb": True, "ma_type": "wma"},
            "styles": {"rsi": {"color": "#ff0000", "line_width": 3}},
            "visible": False,
        }
    ],
}


def test_the_default_chart_round_trips(client: TestClient) -> None:
    settings = AppSettings().model_dump(mode="json")
    settings["chart"] |= {
        "default_chart": DEFAULT_CHART,
        "grid": "horizontal",
        "crosshair": "ohlc",
        "small_chart": None,
        "split": {"columns": 600, "rows": 300},
    }
    assert put(client, 0, settings).status_code == 200
    chart = client.get("/api/settings").json()["settings"]["chart"]
    assert chart["small_chart"] is None
    assert chart["split"] == {"columns": 600, "rows": 300}
    saved = chart["default_chart"]
    assert saved["indicators"][0]["params"] == {"length": 9, "bb": True, "ma_type": "wma"}
    assert saved["indicators"][0]["visible"] is False
    assert {k: saved[k] for k in DEFAULT_CHART if k != "indicators"} == {
        k: v for k, v in DEFAULT_CHART.items() if k != "indicators"
    }


def test_bad_chart_defaults_are_refused(client: TestClient) -> None:
    two = [DEFAULT_CHART["indicators"][0]] * 2
    for chart in (
        {"right_margin": 51},
        {"bars_at_open": 49},
        {"grid": "dots"},
        {"split": {"columns": 800}},
        {"small_chart": {"width": 300}},
        {"default_chart": {**DEFAULT_CHART, "indicators": two}},
        {"default_chart": {**DEFAULT_CHART, "interval": "7m"}},
    ):
        assert put(client, 0, {"chart": chart}).status_code == 422, chart


def test_the_desk_settings_default_and_validate(client: TestClient) -> None:
    # DT14 (ADR 0135): both recording conditions on, no step hidden
    desk = client.get("/api/settings").json()["settings"]["day_trading"]["desk"]
    assert desk == {"require_history": True, "no_entered_on_block": True, "hidden": []}
    saved = put(
        client,
        0,
        {"day_trading": {"desk": {"require_history": False, "hidden": ["news", "alerts"]}}},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["settings"]["day_trading"]["desk"] == {
        "require_history": False,
        "no_entered_on_block": True,
        "hidden": ["news", "alerts"],
    }
    for bad in ({"hidden": ["news", "news"]}, {"hidden": ["broker"]}, {"route": True}):
        assert put(client, 1, {"day_trading": {"desk": bad}}).status_code == 422


def test_the_rail_defaults_round_trips_and_is_checked(client: TestClient) -> None:
    """UT2: closed with seven tabs, Learn and three pages pinned (DP1); an unknown or repeated
    button is a 422; a document saved before UT2 reads the default rail."""
    got = client.get("/api/settings").json()
    assert got["settings"]["general"]["rail"] == {
        "names": False,
        "pinned": [
            "watchlist",
            "data",
            "alerts",
            "tradeplan",
            "strategy",
            "news",
            "chat",
            "learn",
            "today",
            "portfolio",
            "calendar",
        ],
    }
    for bad in (["news", "news"], ["indicators"]):
        settings = AppSettings().model_dump(mode="json")
        settings["general"]["rail"]["pinned"] = bad
        assert put(client, got["revision"], settings).status_code == 422, bad
    settings = AppSettings().model_dump(mode="json")
    settings["general"]["rail"] = {"names": True, "pinned": ["board", "risk"]}
    saved = put(client, got["revision"], settings)
    assert saved.status_code == 200
    assert client.get("/api/settings").json()["settings"]["general"]["rail"] == {
        "names": True,
        "pinned": ["board", "risk"],
    }
    old = AppSettings().model_dump(mode="json")
    del old["general"]["rail"]
    assert put(client, saved.json()["revision"], old).status_code == 200
    assert client.get("/api/settings").json()["settings"]["general"]["rail"]["names"] is False


def test_the_market_strip_round_trips_and_is_checked(client: TestClient) -> None:
    """QW6: SPX, BTC and USDILS at first; four symbols at most, each once; a document saved before
    QW6 reads the defaults."""
    got = client.get("/api/settings").json()
    general = got["settings"]["general"]
    assert general["quick_look"] is True
    assert general["strip"] == {"show": True, "symbols": ["^GSPC", "BTC-USD", "ILS=X"]}
    for bad in (["A", "B", "C", "D", "E"], [""]):
        settings = AppSettings().model_dump(mode="json")
        settings["general"]["strip"]["symbols"] = bad
        assert put(client, got["revision"], settings).status_code == 422, bad
    settings = AppSettings().model_dump(mode="json")
    settings["general"]["strip"] = {"show": False, "symbols": ["MSFT", "SPY", "MSFT"]}
    saved = put(client, got["revision"], settings)
    assert saved.status_code == 200
    strip = client.get("/api/settings").json()["settings"]["general"]["strip"]
    assert strip == {"show": False, "symbols": ["MSFT", "SPY"]}
    old = AppSettings().model_dump(mode="json")
    del old["general"]["strip"], old["general"]["quick_look"]
    assert put(client, saved.json()["revision"], old).status_code == 200
    assert client.get("/api/settings").json()["settings"]["general"] == general


def test_the_market_strip_starts_with_symbols_the_app_has() -> None:
    """QW6: the strip leaves out a symbol the app lacks, so a first one would go unseen."""
    universe = Universe.load(REPO_ROOT / "backend" / "config" / "universe.toml")
    symbols = AppSettings().general.strip.symbols
    assert [i.symbol for s in symbols if (i := universe.resolve(s)) is not None] == symbols
