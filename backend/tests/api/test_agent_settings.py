"""DEF7 (ADR 0134): Settings > Agents moves only what it names: a new board (its count, its
target volatility, its limits, the filter's line), a new account's limits, the service's step and
board capital, the meta-label's minimums and the background task's hours."""

# pyright: reportPrivateUsage=false
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agent.hours import window
from app.agent.meta_filter import RULE, RULE_HASH, Filters, rule, rule_hash
from app.agent.service import AgentService
from app.analysis.meta_models import DEFAULT_MINIMUMS, Minimums, choose
from app.models.agents import BACKGROUND_FROM, BACKGROUND_HOURS, BOARD_CAPITAL, POLL_S
from app.models.settings import Agents
from app.settings_live import read_settings, settings_store
from tests.api.test_accounts import MODEL, clock, model  # noqa: F401  # pyright: ignore[reportUnusedImport] - fixtures
from tests.api.test_recommendations import ALWAYS, LIMIT, _board, _drawn, _model
from tests.conftest import IsolatedSettings

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"


def _agents(client: TestClient, **agents: Any) -> None:
    got = client.get("/api/settings").json()
    settings = got["settings"]
    settings["agents"] |= agents
    r = client.put("/api/settings", json={"revision": got["revision"], "settings": settings})
    assert r.status_code == 200, r.text


def _four(client: TestClient) -> list[str]:
    up = _drawn(client, "up", 100, 1)
    walks = [_drawn(client, f"walk{k}", 0, k) for k in (2, 3, 4)]
    _model(client, "Position — v1", ALWAYS, [*walks, up])
    return [up, *walks]


def test_n_sizes_each_ticket_and_the_portfolio(client: TestClient) -> None:
    _four(client)
    _agents(client, recommendations=2, board_target_volatility_pct=4)
    board = _board(client)
    assert (board["count"], len(board["tickets"]), board["more"]) == (2, 2, 2)
    equal, parity = board["portfolios"]
    for a in equal["allocations"]:  # a half each, cut to the Position profile's 25 % a symbol
        assert (a["asked_pct"], a["amount"]) == (pytest.approx(50), pytest.approx(25_000))
        assert a["cut"] == ["max_symbol"]
    assert parity["target_volatility_pct"] == 4
    # 4 % / (2 x 5 %) = 40 % each asked, cut to the symbol's 25 %.
    assert all(a["asked_pct"] > 25 for a in parity["allocations"])


def test_a_board_s_order_is_sized_on_1_over_n(client: TestClient) -> None:
    from tests.api.test_leaderboard import synthetic  # noqa: PLC0415

    up = synthetic(client, "up", "uptrend", 1)
    _model(client, "Position — v1", LIMIT, [up])
    _agents(client, recommendations=4)
    (t,) = _board(client, capital=50_000)["tickets"]
    assert t["size"]["capital"] == 12_500


def test_the_board_s_limits_are_settings(client: TestClient) -> None:
    _four(client)
    settings = client.get("/api/settings").json()["settings"]["agents"]["limits"]
    _agents(client, limits=settings | {"position": settings["position"] | {"max_symbol_pct": 10}})
    parity = _board(client)["portfolios"][1]
    assert parity["limits"]["max_symbol_pct"] == 10
    assert all(a["amount"] == pytest.approx(10_000) for a in parity["allocations"])


@pytest.mark.parametrize(
    ("limits", "amount", "cut"),
    [
        ({"max_symbol_pct": 15, "max_exposure_pct": 40}, 10_000, ["max_symbol", "max_exposure"]),
        ({"max_symbol_pct": 15, "max_exposure_pct": 60}, 15_000, ["max_symbol"]),
        ({"max_symbol_pct": 15, "max_exposure_pct": None}, 15_000, ["max_symbol"]),
        ({"max_symbol_pct": None, "max_exposure_pct": 40}, 10_000, ["max_exposure"]),
        ({"max_symbol_pct": None, "max_exposure_pct": None}, 20_000, []),
    ],
)
def test_the_board_names_every_limit_that_cut_an_entry(
    client: TestClient, limits: dict[str, float | None], amount: float, cut: list[str]
) -> None:
    """Four tickets ask for a fifth of 100,000 each (AG13)."""
    _four(client)
    settings = client.get("/api/settings").json()["settings"]["agents"]["limits"]
    _agents(client, limits=settings | {"position": settings["position"] | limits})
    equal = _board(client)["portfolios"][0]["allocations"]
    assert [(a["amount"], a["cut"]) for a in equal] == [(pytest.approx(amount), cut)] * 4


def test_the_cash_running_out_is_no_limit(client: TestClient) -> None:
    _four(client)
    settings = client.get("/api/settings").json()["settings"]["agents"]["limits"]
    off = {"max_symbol_pct": 30, "max_exposure_pct": None}
    _agents(client, limits=settings | {"position": settings["position"] | off})
    parity = _board(client)["portfolios"][1]["allocations"]  # each asks for over 30 %
    assert [a["amount"] for a in parity] == [pytest.approx(x) for x in (3e4, 3e4, 3e4, 1e4)]
    assert all(a["cut"] == ["max_symbol"] for a in parity)


def test_the_filter_off_hides_the_line_and_computes_nothing(client: TestClient) -> None:
    _four(client)
    assert _board(client)["tickets"][0]["filter"] is not None
    _agents(client, show_filter=False)
    assert all(t["filter"] is None for t in _board(client)["tickets"])
    shown = client.get("/api/recommendations/position/filter").json()
    assert shown == {
        "status": "failed",
        "filter": None,
        "note": "The filter is off in Settings > Agents",
    }
    filters = cast(Filters, cast(FastAPI, client.app).state.filters)
    assert filters.peek("Position — v1") == ("computing", None)  # never asked


@pytest.mark.usefixtures("clock", "model")
def test_a_new_account_s_limits_are_settings_an_old_one_keeps_its_own(api: TestClient) -> None:
    first = api.post("/api/accounts", json={"profile": "position", "model": MODEL}).json()
    limits = api.get("/api/accounts/limits", params={"profile": "day"}).json()
    assert (limits["kill_drawdown_pct"], limits["daily_loss_pct"]) == (10, 2)
    settings = api.get("/api/settings").json()["settings"]["agents"]["limits"]
    day = settings["day"] | {"kill_drawdown_pct": 12, "daily_loss_pct": None}  # None: off
    position = settings["position"] | {"kill_drawdown_pct": 30}
    _agents(api, limits=settings | {"day": day, "position": position})
    limits = api.get("/api/accounts/limits", params={"profile": "day"}).json()
    assert (limits["kill_drawdown_pct"], limits["daily_loss_pct"]) == (12, None)
    both = api.get("/api/accounts/limits", params={"profile": ["day", "position"]}).json()
    assert both["kill_drawdown_pct"] == 12  # the strictest
    old = api.get(f"/api/agents/{first['id']}").json()
    assert old["definition"]["limits"]["kill_drawdown_pct"] == 20  # as it started


@pytest.mark.usefixtures("clock", "model")
def test_a_start_with_no_capital_takes_settings(api: TestClient) -> None:
    _agents(api, account_capital=50_000)
    started = api.post("/api/accounts", json={"profile": "position", "model": MODEL}).json()
    assert started["capital"] == 50_000


def test_the_service_reads_its_step_and_board_capital_each_time() -> None:
    agents = [Agents(poll_s=60, board_capital=25_000)]
    service = AgentService(
        cast(Any, None), cast(Any, None), cast(Any, None), agents=lambda: agents[0], thread=False
    )
    assert service._agents().poll_s == 60
    agents[0] = Agents()
    assert (service._agents().poll_s, service._agents().board_capital) == (30, BOARD_CAPITAL)


def test_a_settings_read_that_fails_keeps_the_service_s_thread() -> None:
    def locked() -> Agents:
        raise sqlite3.OperationalError("database is locked")

    service = AgentService(
        cast(Any, None), cast(Any, None), cast(Any, None), agents=locked, thread=False
    )
    assert service._poll_s() == POLL_S


# --- The meta-label's minimums -----------------------------------------------------------------


def test_today_s_minimums_are_today_s_rule_and_others_another() -> None:
    assert rule(DEFAULT_MINIMUMS) == RULE
    assert rule_hash(Minimums()) == RULE_HASH == "0c18e51647cf"
    assert rule_hash(Minimums(events=60)) != RULE_HASH
    assert rule_hash(Minimums(epv_gam=10)) == RULE_HASH  # 10 and 10.0: one rule
    assert choose(11.0, None, Minimums(epv_gam=12)) == "linear"
    assert choose(11.0, None) == "gam"


def test_a_filter_of_another_rule_is_stored_beside_today_s(tmp_path: Path) -> None:
    from app.errors import ChartLabError  # noqa: PLC0415
    from app.storage.documents import DocumentStore  # noqa: PLC0415

    store = DocumentStore(tmp_path / "app.db", "meta_filters", ChartLabError)
    minimums = [DEFAULT_MINIMUMS]
    f = Filters(store, store, store, cast(Any, None), cast(Any, None), store, thread=False)
    f._minimums = lambda: minimums[0]
    assert f.key("M") == "M"
    minimums[0] = Minimums(events=80)
    assert f.key("M") == f"M@{rule_hash(Minimums(events=80))}"
    # computed while Settings moved back: stored under the rule it was computed with
    minimums[0] = DEFAULT_MINIMUMS
    h = rule_hash(Minimums(events=80))
    f.compute = lambda name: {"schema_version": 1, "filter": {"rule": h}}
    f.stamp = lambda name: None
    f._make("M")
    assert store.get(f"M@{h}") is not None
    assert store.get("M") is None


def test_the_epv_must_keep_its_hysteresis() -> None:
    with pytest.raises(ValueError, match="EPV"):
        Agents(epv_down=11, epv_gam=10)
    with pytest.raises(ValueError, match="EPV"):
        Agents(epv_up=9)
    assert Agents(epv_gam=12, epv_up=12, epv_down=12).minimums() == Minimums(50, 12, 12, 12)


# --- The background task's hours ---------------------------------------------------------------


def test_the_hours_are_read_from_app_db(tmp_path: Path) -> None:
    env = IsolatedSettings(chartlab_data_dir=tmp_path)
    assert window(env) == "always 15:00 9"  # around the clock from the sign-in (NT1)
    store = settings_store(tmp_path / "app.db")
    doc = read_settings(store).settings.model_dump(mode="json")
    doc["agents"] |= {"background_always": False, "background_from": 7, "background_hours": 12}
    store.put("app", 0, {"schema_version": 3, **doc})
    store.close()
    assert window(env) == "07:00 12"


def test_the_scripts_hold_no_other_copy_of_the_hours() -> None:
    install = (SCRIPTS / "install-agents.ps1").read_text(encoding="utf-8")
    assert "uv run python -m app.agent.hours" in install
    assert not re.search(r"\$At\s*=\s*'", install)
    assert not re.search(r"\[int\]\$Hours\s*=", install)
    background = (SCRIPTS / "agents-background.ps1").read_text(encoding="utf-8")
    assert f"[string]$From = '{BACKGROUND_FROM}:00'" in background
    assert f"[int]$Hours = {BACKGROUND_HOURS}" in background
