"""``POST /api/setup-history`` on the synthetic e2e universe (offline, DT1)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.analysis import session_clock
from app.api.setup_history import SetupSpec
from tests.api.conftest import E2E_DATA


def bars(interval: str, i: int) -> tuple[int, float]:
    """The time (UTC s) and close of bar ``i`` of AAPL's e2e ``interval`` file."""
    cells = (E2E_DATA / interval / "AAPL.csv").read_text(encoding="utf-8").splitlines()[1:][i]
    when, close = cells.split(",")[0], float(cells.split(",")[4])
    stamp = datetime.fromisoformat(when.replace("Z", "+00:00"))
    return int(stamp.replace(tzinfo=stamp.tzinfo or UTC).timestamp()), close


def run(client: TestClient, status: int = 200, **body: Any) -> Any:
    time, close = bars("daily", -300)
    request = {
        "symbol": "AAPL",
        "adjusted": False,  # the CSV closes as they are
        "time": time,
        "entry": close,
        "target": close * 1.05,
        "stop": close * 0.975,
        "h": 20,
        "setup": {"kind": "level", "level": close},
        **body,
    }
    response = client.post("/api/setup-history", json=request)
    assert response.status_code == status, response.text
    return response.json()


def test_a_level_setup_against_every_bar(e2e_client: TestClient) -> None:
    body = run(e2e_client)
    assert body["side"] == "long"
    assert body["origin_time"] == "2025-09-29"
    every, mine = body["baseline"], body["all"]
    assert every["n"] > 1000
    assert mine["n"] == mine["target"] + mine["stop"] + mine["neither"]
    assert mine["mean_net"] < mine["mean_gross"]  # the default commission
    assert mine["lift"] == pytest.approx(mine["mean_net"] - every["mean_net"])
    assert len(body["cells"]) == 6
    assert sum(c["n"] for c in body["cells"]) <= mine["n"]
    assert [e["group"] for e in body["excursions"]] == ["all", "winners", "losers"]
    assert len(body["firings"]) == min(mine["n"], 20)
    assert body["spread"] == "not_charged"  # daily bars pay no spread
    assert body["trials"] == 1


def test_no_costs_leave_net_r_gross(e2e_client: TestClient) -> None:
    body = run(e2e_client, cost_pct=0, slippage_bps=0, spread="off")
    assert body["all"]["mean_net"] == pytest.approx(body["all"]["mean_gross"], rel=1e-12)
    assert body["spread"] == "off"


def test_each_new_configuration_widens_the_interval(e2e_client: TestClient) -> None:
    first = run(e2e_client)
    again = run(e2e_client)
    assert again["trials"] == 1  # the same configuration counts once
    other = run(e2e_client, h=10)
    assert other["trials"] == 2
    assert other["confidence"] == pytest.approx(0.95**0.5)
    width = [g["all"]["ci"][1] - g["all"]["ci"][0] for g in (first, run(e2e_client))]
    assert width[1] > width[0]  # the same firings, a wider interval
    other_symbol = run(e2e_client, symbol="MSFT")
    assert other_symbol["trials"] == 1  # counted per symbol


def test_a_field_the_setup_does_not_use_is_not_a_new_configuration(e2e_client: TestClient) -> None:
    _, close = bars("daily", -300)
    run(e2e_client)
    again = run(e2e_client, setup={"kind": "level", "level": close, "minutes": 5})
    assert again["trials"] == 1


def test_a_python_strategys_entries(api: TestClient) -> None:
    setup = {"kind": "strategy", "strategy": {"source": "python", "name": "breakout_weekly_trend"}}
    body = run(api, setup=setup)
    assert body["all"]["n"] > 10
    level = run(api)["baseline"]  # the same bars as any other setup
    assert (body["baseline"]["n"], body["baseline"]["mean_net"]) == (level["n"], level["mean_net"])


def test_an_opening_range_breakout_on_hourly_bars(e2e_client: TestClient) -> None:
    time, close = bars("1h", -10)
    body = run(
        e2e_client,
        interval="1h",
        time=time,
        entry=close,
        target=close * 0.99,
        stop=close * 1.005,
        h=4,
        setup={"kind": "orb", "minutes": 60},
    )
    assert body["side"] == "short"
    assert isinstance(body["origin_time"], int)
    assert body["spread"] == "not_charged"
    assert body["spread_note"]
    assert body["baseline"]["n"] > 0


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"setup": {"kind": "orb"}}, "invalid_plan"),  # daily bars
        ({"stop": 1e9}, "invalid_plan"),  # the entry is not between
        ({"cursor": 0}, "invalid_plan"),  # the entry after the cursor
        ({"time": 0}, "not_enough_history"),
        ({"setup": {"kind": "strategy", "strategy": {"source": "saved", "name": "none"}}},
         "invalid_plan"),
    ],
)  # fmt: skip
def test_refusals(e2e_client: TestClient, change: dict[str, Any], code: str) -> None:
    assert run(e2e_client, 422, **change)["code"] == code


def test_a_setup_without_its_level_is_refused(e2e_client: TestClient) -> None:
    run(e2e_client, 422, setup={"kind": "level"})


def test_the_settings_keep_the_knobs_and_my_defaults(client: TestClient) -> None:
    settings = client.get("/api/settings").json()["settings"]
    assert settings["day_trading"]["setup_history"]["confidence"] == 0.95
    settings["day_trading"]["setup_history"]["confidence"] = 0.999999
    mine = {"setup": "orb", "minutes": 15, "cost_pct": 0.02, "slippage_bps": 1, "spread": "quoted"}
    settings["my_defaults"]["setup_history"] = mine
    response = client.put("/api/settings", json={"revision": 0, "settings": settings})
    assert response.status_code == 200, response.text
    saved = client.get("/api/settings").json()["settings"]
    assert saved["day_trading"]["setup_history"]["confidence"] == 0.999999
    assert saved["my_defaults"]["setup_history"] == mine


@pytest.mark.parametrize(
    "knobs",
    [{"confidence": 0.79}, {"confidence": 1}, {"near_points": 20, "far_points": 15}, {"x": 1}],
)
def test_knobs_out_of_range_are_refused(client: TestClient, knobs: dict[str, Any]) -> None:
    settings = client.get("/api/settings").json()["settings"]
    settings["day_trading"]["setup_history"].update(knobs)
    response = client.put("/api/settings", json={"revision": 0, "settings": settings})
    assert response.status_code == 422


def test_the_firing_on_the_drawings_own_bar_is_not_skipped(e2e_client: TestClient) -> None:
    """DT16's review (DT-D10, ADR 0140): the origin bar's firing has no next bar to enter on
    yet; it is the drawing itself, not a firing that could not enter."""
    i = next(i for i in range(-300, -200) if bars("daily", i)[1] > bars("daily", i - 1)[1])
    (time, close), (before, prev) = bars("daily", i), bars("daily", i - 1)
    level = {"kind": "level", "level": (close + prev) / 2}  # the origin bar crosses it upward
    fires = run(e2e_client, time=time, entry=close, target=close * 1.05, stop=close * 0.975,
                setup=level)  # fmt: skip
    quiet = run(e2e_client, time=before, entry=prev, target=prev * 1.05, stop=prev * 0.975,
                setup=level)  # fmt: skip
    assert fires["skipped"] == quiet["skipped"]


def test_history_refuses_an_intraday_calendar_it_does_not_model(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DT16's review (DT-D8, ADR 0140): Tel Aviv's and futures' intraday sessions are not the
    NYSE's, so History would read the wrong close; it refuses as the clock and the exits do."""

    def supported(_info: object) -> bool:
        return False

    monkeypatch.setattr(session_clock, "supported", supported)
    time, close = bars("1h", -10)
    got = run(e2e_client, 422, interval="1h", time=time, entry=close, target=close * 0.99,
              stop=close * 1.005, h=4, setup={"kind": "orb", "minutes": 60})  # fmt: skip
    assert "daily bars" in got["detail"]
    run(e2e_client)  # daily bars still run


def test_a_flat_by_before_the_open_is_refused(e2e_client: TestClient) -> None:
    """DT17 (A11): a flat-by at or before the session's open closes every firing before it
    enters; History refused nothing and showed n = 0. Now it says why, as the Plan tab does."""
    time, close = bars("1h", -10)
    got = run(e2e_client, 422, interval="1h", time=time, entry=close, target=close * 0.99,
              stop=close * 1.005, h=4, setup={"kind": "orb", "minutes": 60},
              flat_by="09:00")  # fmt: skip
    assert "flat-by 09:00 is not after the session's open" in got["detail"]


def test_the_opening_range_is_15_minutes_by_default() -> None:
    """DT16's review (DT-D11, ADR 0140): the scan's and Draw the plan's range, everywhere."""
    assert SetupSpec(kind="orb").minutes == 15
