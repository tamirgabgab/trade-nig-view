"""DEF10 (ADR 0139): my indicators and drawings are a layer above the registry, so nothing moves.

Each ``fixtures/def10_<name>_before.json`` was recorded on the code before DEF10
(``DEF10_RECORD=1``, commit ``50395968``): the registry as listed, every indicator computed with
its defaults, a saved layout with indicators, and a v3 settings document holding a default chart.
After DEF10 they read the same; the only additions allowed are the new optional fields.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.models.settings import AppSettings
from app.storage.documents import DocumentStore
from tests.api.xy8_settings import without_def12
from tests.snapshots import (
    LK1_IDS,
    LK2_IDS,
    LK3_IDS,
    LK4_IDS,
    LK5_IDS,
    XY5_IDS,
    XY5_OUTPUT_KEYS,
    XY5_RESPONSE_KEYS,
)

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: Fields DEF10 added to a response: the new section, my defaults' new entries, a style's new
#: optional fields (``test_settings`` and the layout tests check them).
#: DEF10's new optional fields, DT16's (Settings > Probabilities' end block, ADR 0140) and DEF11's
#: section (ADR 0141), made in parallel; QB1's indicator and Settings > Quant (ADR 0142); DT17's
#: confidence that beats the constant (ADR 0144); QB6's ten indicators (ADR 0152); NT3's
#: Expression indicators (ADR 0166); XY5's and LK1's indicators.
NEW_INDICATORS = {
    "residual_mr",
    "adx",
    "supertrend",
    "keltner",
    "momentum_12_1",
    "high_52w",
    "rvol",
    "avwap",
    "beta_vs",
    "corr_vs",
    "rel_strength",
    "expr",
    "expr_price",
    *XY5_IDS,
    *LK1_IDS,
    *LK2_IDS,
    *LK3_IDS,
    *LK4_IDS,
    *LK5_IDS,
}
NEW = {
    "higher_interval",  # LP8
    "interval",  # LP8
    "tools",
    "indicators",
    "drawings",
    "line_style",
    "visible",
    "min_end_block",
    "privacy",
    "beats_confidence",
    "quant",
    "marks",  # LP2: the chart markers setting
    "min_tag",  # LP4: the decisions a tag needs in the journal's lessons
    "notifications",  # NT1: Settings > Notifications
    "background_always",  # NT1: the background task around the clock
    *XY5_OUTPUT_KEYS,  # XY5: an output a rule may read
    *XY5_RESPONSE_KEYS,  # XY5: the drawing offsets and the notes of an empty line
    "chat",  # XY8: Settings > Claude's Chat task
    "rail",  # UT2: Settings > General > Side panel tabs
    "today_seen",  # UT5: the last look at Today
    "today",  # DH6: Today's cards
    "planner_seen",  # UT7: the tabs whose assumptions were shown
    "navigator",  # UT8: the strip under the chart
    "portfolio",  # XY14, XY15: Settings > Portfolio
    "objective",  # TY0: Settings > Planner > What counts as better
    "linkage",  # ES7: Settings > Equity > Cost linked to
    "study_nominal",  # ES7: Settings > Tax
    "losses",  # RM0: Settings > Tax
    "lanes",  # LK9b: the names, colours and buses of the Logic analyzer's lanes
    "lane_style",  # LK9b: a line or filled blocks
    "quick_look",  # QW6: the card about a list's symbol
    "strip",  # QW6: the market strip
    "cash_interest",  # BT1: idle cash earns the risk-free rate
    "risk_fall_pct",  # BT1: the cuts-risk role's share of holding's fall
    "passport_keep_pct",  # BT3: the Sharpe a robustness check must leave
    *NEW_INDICATORS,
}

LAYOUT: dict[str, Any] = {
    "revision": 0,
    "charts": [
        {
            "symbol": "AAPL",
            "interval": "1D",
            "chart_type": "candles",
            "scale_mode": "normal",
            "indicators": [
                {"uid": "rsi-1", "id": "rsi", "params": {"length": 9}},
                {
                    "uid": "macd-2",
                    "id": "macd",
                    "styles": {"macd": {"color": "#ff0000", "line_width": 3}},
                    "visible": False,
                },
            ],
        }
    ],
}

DEFAULT_CHART: dict[str, Any] = {
    "interval": "1h",
    "chart_type": "line",
    "line_source": "high",
    "scale_mode": "log",
    "indicators": [
        {"uid": "ema-1", "id": "ema", "params": {"length": 50}},
        {"uid": "bb-2", "id": "bb", "styles": {"upper": {"color": "#00ff00", "line_width": 1}}},
    ],
}


def _style(color: str, **more: Any) -> dict[str, Any]:
    return {"color": color, "line_width": 2, **more}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _put(client: TestClient, revision: int, settings: dict[str, Any]) -> Any:
    return client.put("/api/settings", json={"revision": revision, "settings": settings})


def _close(got: Any, want: Any, at: str = "") -> None:
    if isinstance(want, dict):
        added = set(got) - set(want)  # pyright: ignore[reportUnknownArgumentType]
        assert added <= NEW, f"{at}: {added}"
        assert set(want) <= set(got), at  # pyright: ignore[reportUnknownArgumentType]
        for k, w in want.items():  # pyright: ignore[reportUnknownVariableType]
            _close(got[k], w, f"{at}.{k}")
    elif isinstance(want, list):
        assert len(got) == len(want), at  # pyright: ignore[reportUnknownArgumentType]
        for i, (g, w) in enumerate(zip(got, want, strict=True)):  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            _close(g, w, f"{at}[{i}]")
    elif isinstance(want, float) and isinstance(got, float):
        assert got == pytest.approx(want, rel=1e-9, abs=1e-12), at
    else:
        assert got == want, at


def _before(name: str, got: Any) -> Any:
    """The recorded response (``DEF10_RECORD=1`` writes it, once, on the code before DEF10)."""
    path = FIXTURES / f"def10_{name}_before.json"
    if os.environ.get("DEF10_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, separators=(",", ":")))
    return json.loads(path.read_text())


def test_the_registry_reads_as_before(client: TestClient) -> None:
    got = [s for s in client.get("/api/indicators").json() if s["id"] not in NEW_INDICATORS]
    _close(got, _before("registry", got))


#: My defaults for a few indicators (DEF10): saved, they move no value the backend computes.
MINE: dict[str, Any] = {
    "rsi": {"params": {"length": 9}, "styles": {"rsi": _style("#ff00ff", line_style="dashed")}},
    "macd": {"params": {"fast_length": 8}, "styles": {"hist": _style("#00ff00", visible=False)}},
    "sma": {"params": {"length": 50}},
}


@pytest.mark.parametrize("with_mine", [False, True], ids=["without", "with_my_defaults"])
def test_every_indicator_at_its_defaults_computes_as_before(
    client: TestClient, with_mine: bool
) -> None:
    if with_mine:
        doc = AppSettings().model_dump(mode="json")
        doc["my_defaults"]["indicators"] = MINE
        assert _put(client, 0, doc).status_code == 200
    ids = [spec["id"] for spec in client.get("/api/indicators").json()]
    got: dict[str, Any] = {}
    for indicator in ids:
        response = client.post(
            "/api/indicators/compute",
            json={"symbol": "AAPL", "id": indicator, "start": 1_745_000_000},
        )
        assert response.status_code == 200, f"{indicator}: {response.text}"
        got[indicator] = response.json()
    _close(got, _before("indicators", got))


def test_a_saved_layout_reads_as_before(client: TestClient) -> None:
    saved = client.put("/api/layouts/def10", json=LAYOUT)
    assert saved.status_code == 200, saved.text
    got = client.get("/api/layouts/def10").json()
    got = {k: v for k, v in got.items() if k not in {"updated_at"}}
    _close(got, _before("layout", got))


def test_a_v3_document_with_a_default_chart_reads_as_before(client: TestClient) -> None:
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    store.put("app", 0, {"schema_version": 3, "chart": {"default_chart": DEFAULT_CHART}})
    got = without_def12(client.get("/api/settings").json()["settings"])
    _close(got, _before("settings", got))


def test_my_defaults_and_the_tools_default_to_nothing_saved(client: TestClient) -> None:
    got = client.get("/api/settings").json()["settings"]
    assert got["my_defaults"]["indicators"] == {}
    assert got["my_defaults"]["drawings"] == {}
    assert got["tools"] == {
        "favourites": [],
        "recent": [],
        "recent_symbols": [],
        "recent_symbols_kept": 10,
        "magnet": "off",
        "stay_in_drawing": False,
        "last_tool": {},
        "icon": "arrow-up",
        "last_style": {},
        "lanes": {},
    }


def test_my_indicators_drawings_and_tools_round_trip(client: TestClient) -> None:
    doc = AppSettings().model_dump(mode="json")
    doc["my_defaults"]["indicators"] = MINE
    doc["my_defaults"]["drawings"] = {
        "rectangle": {
            "line_color": "#112233",
            "line_width": 3,
            "line_style": "dotted",
            "fill": False,
        },
        "text": {"line_color": "#445566", "font_size": 20},
    }
    doc["tools"] = {
        "favourites": ["rsi", "ema"],
        "recent": ["sma"],
        "recent_symbols": ["TSLA", "AAPL"],
        "recent_symbols_kept": 5,
        "magnet": "strong",
        "stay_in_drawing": True,
        "last_tool": {"lines": "ray"},
        "icon": "flag",
        "last_style": {
            # In full: the fields a tool does not take read back as null, as my defaults do.
            "trend_line": {
                "line_color": "#AA0000",
                "line_width": 3,
                "line_style": "dashed",
                "fill": None,
                "font_size": None,
            },
            "rectangle": {
                "line_color": "#00AA00",
                "line_width": 1,
                "line_style": "solid",
                "fill": False,
                "font_size": None,
            },
        },
        "lanes": {
            "watcher:a1": {
                "names": {"2": "Dip", "-1": "Entry"},
                "colors": {"2": "#00FF00"},
                "buses": {"1": {"lanes": [3, 5], "format": "hex"}},
            },
            "expression:rsi(14) < 45.5": {"names": {"0": "Low"}, "colors": {}, "buses": {}},
        },
    }
    assert _put(client, 0, doc).status_code == 200
    got = client.get("/api/settings").json()["settings"]
    assert got["tools"] == doc["tools"]
    rsi = got["my_defaults"]["indicators"]["rsi"]
    assert rsi["params"] == {"length": 9}
    assert rsi["styles"]["rsi"] == _style("#ff00ff", line_style="dashed", visible=True)
    assert got["my_defaults"]["indicators"]["macd"]["styles"]["hist"]["visible"] is False
    text = got["my_defaults"]["drawings"]["text"]
    assert text == {
        "line_color": "#445566",
        "line_width": 2,
        "line_style": "solid",
        "fill": None,
        "font_size": 20,
    }


@pytest.mark.parametrize(
    ("mine", "says"),
    [
        ({"nope": {}}, "Unknown indicator: nope"),
        ({"rsi": {"params": {"lenght": 9}}}, "Unknown parameter"),
        ({"rsi": {"params": {"length": 0}}}, "must be >= 1"),
        ({"rsi": {"params": {"length": 5001}}}, "must be <= 5,000, got 5,001"),
        ({"rsi": {"params": {"length": 9.5}}}, "must be an integer"),
        ({"rsi": {"params": {"source": "volume?"}}}, "must be one of"),
        ({"rsi": {"styles": {"nope": _style("#000000")}}}, "has no output nope"),
        ({"macd": {"styles": {"hist": _style("#000000", line_style="dashed")}}}, "not a line"),
    ],
)
def test_an_indicator_default_the_registry_refuses_is_a_422(
    client: TestClient, mine: dict[str, Any], says: str
) -> None:
    doc = AppSettings().model_dump(mode="json")
    doc["my_defaults"]["indicators"] = mine
    response = _put(client, 0, doc)
    assert response.status_code == 422, response.text
    assert says in response.json()["detail"]
    assert client.get("/api/settings").json()["revision"] == 0  # nothing saved


_LOOK = {"line_color": "#123456", "line_width": 2, "line_style": "solid"}


@pytest.mark.parametrize(
    "bad",
    [
        {"my_defaults": {"drawings": {"text": {"font_size": 49}}}},
        {"my_defaults": {"drawings": {"text": {"line_width": 5}}}},
        {"my_defaults": {"drawings": {"pencil": {}}}},
        # A field of another tool (each would make every new drawing of this one a 422).
        {"my_defaults": {"drawings": {"trend_line": {**_LOOK, "fill": True}}}},
        {"my_defaults": {"drawings": {"rectangle": {**_LOOK, "font_size": 14}}}},
        {"my_defaults": {"indicators": {"rsi": {"styles": {"rsi": _style("red")}}}}},
        {"tools": {"magnet": "glue"}},
        {"tools": {"recent": ["a", "b", "c", "d", "e", "f", "g"]}},
        {"tools": {"recent_symbols": [f"S{i}" for i in range(21)]}},
        {"tools": {"recent_symbols_kept": 21}},
        {"tools": {"last_tool": {"lines": "pencil"}}},
        {"tools": {"icon": "smile"}},
        {"tools": {"last_style": {"trend_line": {**_LOOK, "fill": True}}}},
        {"tools": {"last_style": {"pencil": _LOOK}}},
        {"tools": {"lanes": {"watcher:a1": {"names": {"1": "n" * 41}}}}},
        {"tools": {"lanes": {"watcher:a1": {"colors": {"1": "red"}}}}},
        {"tools": {"lanes": {"watcher:a1": {"buses": {"1": {"lanes": [3]}}}}}},
        {
            "tools": {
                "lanes": {"watcher:a1": {"buses": {"1": {"lanes": [3, 5], "format": "octal"}}}}
            }
        },
    ],
)
def test_bad_drawing_defaults_and_tools_are_refused(
    client: TestClient, bad: dict[str, Any]
) -> None:
    doc = AppSettings().model_dump(mode="json")
    for section, value in bad.items():
        doc[section] = {**doc[section], **value}
    assert _put(client, 0, doc).status_code == 422


def test_an_entry_the_registry_no_longer_takes_does_not_block_other_saves(
    client: TestClient,
) -> None:
    """A stored my default the registry no longer takes (a param removed since) is not checked
    again: the frontend drops it quietly where it is used."""
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    stale = {"rsi": {"params": {"gone": 3}, "styles": {}}}
    store.put("app", 0, {"schema_version": 3, "my_defaults": {"indicators": stale}})
    doc = client.get("/api/settings").json()["settings"]
    assert doc["my_defaults"]["indicators"] == stale
    doc["appearance"]["theme"] = "paper"
    assert _put(client, 1, doc).status_code == 200
    doc["my_defaults"]["indicators"]["rsi"]["params"]["gone"] = 4  # changed: checked
    assert _put(client, 2, doc).status_code == 422


def test_a_layout_keeps_an_output_s_line_style_and_visibility(client: TestClient) -> None:
    layout = json.loads(json.dumps(LAYOUT))
    styles = {"signal": _style("#123456", line_style="dotted", visible=False)}
    layout["charts"][0]["indicators"][1]["styles"] = styles
    assert client.put("/api/layouts/def10", json=layout).status_code == 200
    got = client.get("/api/layouts/def10").json()["charts"][0]["indicators"][1]["styles"]
    assert got == styles
    bad = json.loads(json.dumps(layout))
    bad["charts"][0]["indicators"][1]["styles"]["signal"]["line_style"] = "wavy"
    assert client.put("/api/layouts/def10", json={**bad, "revision": 1}).status_code == 422
