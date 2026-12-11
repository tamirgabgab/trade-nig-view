"""DT2 and DT3 on the synthetic e2e universe (offline): the Trade plan's session clock
(``GET /api/trade-plan`` with ``same_time``), the user's flat-by on the History tab
(``POST /api/setup-history``) and the exit rules (``GET /api/trade-plan/exits``)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.analysis import trade_plan as tp
from app.api import trade_exits as api_exits
from app.api import trade_plan as api
from tests.api.conftest import E2E_DATA


def _rows(interval: str) -> list[str]:
    return (E2E_DATA / interval / "AAPL.csv").read_text(encoding="utf-8").splitlines()[1:]


#: The e2e universe's intraday files are short: 40 sessions of 1h bars (a month of them warms the
#: volatility up), 20 of 5m. The session clock's tests run on 1h bars with a smaller minimum of
#: paths; the analysis' own tests (``tests/unit/analysis``) run on long synthetic sessions.
ROWS = {"1h": _rows("1h"), "5m": _rows("5m")}


def bar(i: int, interval: str = "1h") -> tuple[int, float]:
    """(UTC s, close) of AAPL's bar ``i``."""
    cells = ROWS[interval][i].split(",")
    return int(datetime.fromisoformat(cells[0]).timestamp()), float(cells[4])


@pytest.fixture
def few(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tp, "MIN_PATHS", 20)
    monkeypatch.setattr(tp, "MIN_RECENT", 5)


def get(client: TestClient, path: str, status: int = 200, **params: Any) -> Any:
    params = {"symbol": "AAPL", "adjusted": "false", "interval": "1h", **params}
    response = client.get(path, params=params)
    assert response.status_code == status, response.text
    return response.json()


def plan_at(i: int, **extra: Any) -> dict[str, Any]:
    t, c = bar(i)
    return {"time": t, "entry": c, "target": c * 1.01, "stop": c * 0.995, "h": 5, **extra}


def test_the_clock_off_is_the_plan_as_before(e2e_client: TestClient) -> None:
    plain = get(e2e_client, "/api/trade-plan", **plan_at(-6))
    off = get(e2e_client, "/api/trade-plan", **plan_at(-6, same_time="false", k=5))
    assert plain == off
    assert plain["clock"] is None
    assert plain["summary"]["p_flat"] == 0
    assert plain["summary"]["flat_fan"] is None


@pytest.mark.usefixtures("few")
def test_the_clock_reads_the_same_time_of_day_to_flat_by(e2e_client: TestClient) -> None:
    body = get(e2e_client, "/api/trade-plan", **plan_at(-5, same_time="true", k=1))
    clock, s = body["clock"], body["summary"]
    assert clock["k"] == 1
    assert clock["bars_left"] == 4  # the bar opening at 16:30 UTC: 17:30 ... 20:30 end by 21:00
    assert 20 <= s["paths"] <= 3 * 39  # three places in each earlier session with a volatility
    assert s["p_flat"] > 0  # 5 bars do not fit before the close
    low, mid, high = s["flat_fan"]
    assert low <= mid <= high
    assert abs(s["p_target"] + s["p_stop"] + s["p_neither"] - 1) < 1e-9
    assert s["p_flat"] <= s["p_neither"] + 1e-12
    assert clock["recent_paths"] <= s["paths"]
    assert (clock["recent"] is None) == (clock["recent_why"] is not None)


def test_the_recent_window_says_why_it_has_no_numbers() -> None:
    """DT17 (A6): too few recent paths, or enough that none reached the entry, said apart."""
    assert api._recent_why(False, 5) is None  # pyright: ignore[reportPrivateUsage]
    assert api._recent_why(True, 5) == "too few paths (5 of 20)"  # pyright: ignore[reportPrivateUsage]
    assert api._recent_why(True, 203) == "no path reached the entry"  # pyright: ignore[reportPrivateUsage]


@pytest.mark.usefixtures("few")
def test_a_shorts_fan_is_prices_ascending(e2e_client: TestClient) -> None:
    t, c = bar(-5)
    short = {"time": t, "entry": c, "target": c * 0.99, "stop": c * 1.005, "h": 5}
    body = get(e2e_client, "/api/trade-plan", 200, **short, same_time="true", k=1)
    low, mid, high = body["summary"]["flat_fan"]
    assert low <= mid <= high


def test_too_few_paths_and_an_entry_after_flat_by(e2e_client: TestClient) -> None:
    body = get(e2e_client, "/api/trade-plan", 422, **plan_at(-5, same_time="true", k=0))
    assert "widen" in body["detail"]
    late = plan_at(-5, same_time="true", k=3, flat_by="11:00")
    body = get(e2e_client, "/api/trade-plan", 422, **late)
    assert "flat-by" in body["detail"]


def test_the_clock_needs_intraday_bars(e2e_client: TestClient) -> None:
    get(e2e_client, "/api/trade-plan", 422, **plan_at(-5, same_time="true", interval="1D"))


def history(client: TestClient, **extra: Any) -> Any:
    t, c = bar(-1)
    body = {
        "symbol": "AAPL",
        "adjusted": False,
        "interval": "1h",
        "time": t,
        "entry": c,
        "target": c * 1.003,
        "stop": c * 0.998,
        "h": 12,
        "setup": {"kind": "level", "level": c},
        **extra,
    }
    response = client.post("/api/setup-history", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_my_flat_by_on_the_history_tab(e2e_client: TestClient) -> None:
    close = history(e2e_client)
    again = history(e2e_client)
    assert again["trials"] == close["trials"] == 1  # no flat-by: the same configuration
    mine = history(e2e_client, flat_by="13:00")
    assert mine["trials"] == 2  # a time of my own is a new try
    assert mine["all"]["n"] <= close["all"]["n"]  # no entry in the afternoon
    assert close["exit_levels"]["stop_quantile"] == 0.9
    assert close["exit_levels"]["firings"] == close["all"]["n"]


def exits(client: TestClient, status: int = 200, i: int = -20, **extra: Any) -> Any:
    t, c = bar(i, "5m")
    params = {"interval": "5m", "time": t, "entry": c, "target": c * 1.01, "stop": c * 0.99}
    params.update(extra)
    return get(client, "/api/trade-plan/exits", status, **params)


def ticks(x: float) -> float:
    return abs(x * 100 - round(x * 100))


def test_the_stop_rules_on_the_tick(e2e_client: TestClient) -> None:
    _, c = bar(-20, "5m")
    pct = exits(e2e_client, rule="percent", percent=1, target_r=2)
    assert pct["stop"] <= c * 0.99 + 1e-9
    assert ticks(pct["stop"]) < 1e-6
    assert pct["target"] == pytest.approx(round((c + 2 * (c - pct["stop"])) * 100) / 100)
    atr = exits(e2e_client, rule="atr", k=2)
    assert atr["atr"] > 0
    assert atr["stop"] <= c - 2 * atr["atr"] + 1e-9
    mid = exits(e2e_client, rule="range_mid", minutes=15)
    assert mid["range_low"] <= mid["stop"] + 0.01 <= mid["range_high"] + 0.01


@pytest.mark.parametrize(
    ("extra", "code"),
    [
        ({"rule": "price", "price": 1000.0}, "wrong_side_stop"),
        ({"target_price": 1.0}, "wrong_side_target"),
        ({"rule": "range_mid", "interval": "1D"}, "intraday_only"),
        ({"rule": "range_mid", "minutes": 390}, "range_forming"),
        ({"flat_by": "10:00"}, "after_flat"),
    ],
)
def test_refusals_with_their_fix(e2e_client: TestClient, extra: dict[str, Any], code: str) -> None:
    body = exits(e2e_client, **extra)
    assert code in {r["code"] for r in body["refusals"]}
    assert all(r["fix"] for r in body["refusals"])


def test_the_spread_floor_is_not_checked_without_a_table(e2e_client: TestClient) -> None:
    body = exits(e2e_client)
    assert body["spread"]["status"] == "not_checked"
    assert body["spread"]["note"]


def test_the_exits_say_flat_by_is_not_checked_off_the_modelled_calendars(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DT17 (A11, ADR 0124's promise): on a calendar the clock does not model, flat-by is not
    checked, and the exits say so (as the spread's "not checked")."""
    assert exits(e2e_client)["flat_by_note"] is None

    def unsupported(_info: object) -> bool:
        return False

    monkeypatch.setattr(api_exits.sc, "supported", unsupported)
    note = exits(e2e_client)["flat_by_note"]
    assert note is not None
    assert note.startswith("Flat-by not checked")
