"""The skills send the saved Settings parts the screen sends (DT-D1): with a non-default
Settings document saved, each skill's request is compared, field by field, with the request the
screen builds for the same drawing and the same settings. Each expected request is written by hand
from the frontend function named beside it."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterator
from typing import Any, cast
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from app.api.setup_history import SetupHistoryRequest, SetupSpec
from app.display import fmt, use_settings
from app.models import calc
from app.models import settings as models
from app.models.settings import AppSettings, SetupHistorySettings
from tests.skills.conftest import NOW, Ran, ca
from tests.skills.test_skill_runs import draw, ok, sent

Skill = Callable[..., Ran]

#: A saved document far from the defaults: every part a skill's request carries is changed.
CHANGES: dict[str, Any] = {
    "day_trading": {
        "sizing": {"account": 100_000, "max_loss_usd": 50, "min_reward_risk": 2},
        "check": {
            "day_loss_usd": 120,
            "trades_a_day": 3,
            "window_start": "09:35",
            "window_end": "15:45",
        },
        "setup_history": {"confidence": 0.8, "recent_days_intraday": 30},
        "session_clock": {"k": 3, "flat_by": "time", "flat_by_time": "15:30"},
        "exits": {"stop_mae_pct": 80, "target_mfe_pct": 60},
        "probabilities": {"coverage_low": 0.6, "coverage_high": 0.7},
        "why": {"steps": 20},
        "alerts": {"flat_by_lead_min": 10, "rearm_pct": 0.5},
        "scan": {"minutes": 20, "side": "both"},
    },
    "storage": {"history_bars": 100_000},
    "quant": {"window": 50, "fdr_q": 0.05, "min_half_life": 3.0},
    "calculations": {"var_levels": [0.95, 0.99]},
    "my_defaults": {
        "setup_history": {
            "setup": "level",
            "minutes": 20,
            "cost_pct": 0.1,
            "slippage_bps": 2,
            "spread": "quoted",
        }
    },
}


def merged(base: dict[str, Any], change: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in change.items():
        nested = isinstance(value, dict)
        out[key] = merged(out[key] or {}, cast("dict[str, Any]", value)) if nested else value
    return out


@pytest.fixture
def saved(api: TestClient) -> Iterator[dict[str, Any]]:
    """The non-default document, saved as Settings saves it (``PUT /settings``)."""
    document = ok(api.get("/api/settings"))
    settings = merged(document["settings"], CHANGES)
    put = {"revision": document["revision"], "settings": settings}
    yield ok(api.put("/api/settings", json=put))["settings"]
    use_settings(AppSettings())  # the backend's text: back to the defaults for the next test


def query(ran: Ran, path: str) -> dict[str, list[str]]:
    """The last ``GET path`` request's query, by parameter."""
    url = next(u for m, u, _ in reversed(ran.wire.calls) if (m, u.split("?")[0]) == ("GET", path))
    return parse_qs(urlsplit(url).query)


def size_request(
    plan: dict[str, Any], dt: dict[str, Any], *, trade: Any = None, odds_p: Any = None
) -> dict[str, Any]:
    """``useSizeCheck``'s request (frontend/src/components/useSizeCheck.ts) before a History Run:
    no edge, Settings > Day trading's sizing and check as saved (``sanitizeSizing`` and
    ``sanitizeCheck`` keep a saved document as it is)."""
    return {
        "symbol": "AAPL",
        "entry": plan["entry"],
        "stop": plan["stop"],
        "target": plan["target"],
        "immediate": True,
        "model": False,
        "account_id": None,
        "edge": None,
        "sizing": dt["sizing"],
        "check": dt["check"],
        "trade": trade,
        "odds_p": odds_p,
    }


def drawn(plan: dict[str, Any], interval: str, h: int) -> dict[str, Any]:
    """The drawing's part of a ``DrawnPlanRequest`` (``SetupHistoryPanel``, ``OddsPanel``)."""
    keys = ("time", "entry", "target", "stop")
    return {
        "symbol": "AAPL",
        "interval": interval,
        "adjusted": True,
        **{k: plan[k] for k in keys},
        "h": h,
        "cursor": None,
    }


def level_at(entry: float) -> float:
    """The History form's level: the entry on AAPL's tick of 0.01, ``Math.round``-ed."""
    return math.floor(entry * 100 + 0.5) / 100


def odds_request(
    plan: dict[str, Any], s: dict[str, Any], interval: str, h: int, flat_by: str | None
) -> dict[str, Any]:
    """``OddsPanel``'s request (frontend/src/components/OddsPanel.tsx) through ``runOdds``'s
    ``withHistory`` (frontend/src/api/historyLimit.ts): the History form's setup (mounted with
    the tabs; here the saved "my default", a level at the entry), flat-by only on intraday bars
    (``flatByOf``)."""
    dt = s["day_trading"]
    setup = {"kind": "level", "minutes": 20, "level": level_at(plan["entry"]), "strategy": None}
    return {
        **drawn(plan, interval, h),
        "flat_by": flat_by,
        "setup": setup,
        "meta_model": None,
        "settings": dt["probabilities"],
        "what_if": dt["why"],
        "quant": s["quant"],
        "history_limit": 100_000,
    }


def test_saved_document_is_not_the_default(saved: dict[str, Any]) -> None:
    dt = saved["day_trading"]
    assert dt["sizing"]["account"] == 100_000
    assert dt["probabilities"]["coverage_low"] == 0.6
    assert saved["my_defaults"]["setup_history"]["minutes"] == 20


# --- chartlab-size, chartlab-check -------------------------------------------------------------


def test_size_and_check_send_sizing_and_check(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    plan = draw(api, "5m", 3, 1.05, 0.97)
    # Without --interval and --h no `trade` (DT8's span) is sent: the drawing's width in bars is
    # not given (test_check_warns_of_earnings_inside_the_trade sends it).
    expected = size_request(plan, saved["day_trading"])
    for name in ("chartlab-size", "chartlab-check"):
        ran = skill(api, name, "AAPL", now=NOW.timestamp())
        assert ran.code == 0, ran.out
        assert sent(ran, "POST", "/trade-plan/size") == expected


def test_size_blocks_on_the_saved_limits(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    """The finding's case: max loss $50 sizes far smaller than the default 1 % of $10,000."""
    draw(api, "5m", 3, 1.05, 0.97)
    ran = skill(api, "chartlab-size", "AAPL", now=NOW.timestamp())
    s = ran.wire.answers[-1]
    assert next(r for r in s["rows"] if r["id"] == "max_loss")["money"] == 50
    assert s["reward_risk"] < 2  # 5 % up, 3 % down: under the saved minimum of 2
    assert s["check"]["passed"] is False  # BLOCK, where the defaults (1.5) pass it


# --- chartlab-history --------------------------------------------------------------------------


def test_history_sends_the_history_tabs_request(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    plan = draw(api, "1D", 30, 1.05, 0.97)
    argv = ("AAPL", "--interval", "1D", "--h", "10", "--setup", "level", "--level", "22")
    ran = skill(api, "chartlab-history", *argv)
    assert ran.code == 0, ran.out
    # SetupHistoryPanel's request (frontend/src/components/SetupHistoryPanel.tsx): the form from
    # my default (setup costs and range), the knobs as saved, flat-by only intraday (daily: null),
    # DT3's percentiles / 100, Settings > Storage's history limit (`withHistory`).
    assert sent(ran, "POST", "/setup-history") == {
        **drawn(plan, "1D", 10),
        "setup": {"kind": "level", "minutes": 20, "level": 22.0, "strategy": None},
        "cost_pct": 0.1,
        "slippage_bps": 2,
        "spread": "quoted",
        "settings": saved["day_trading"]["setup_history"],
        "flat_by": None,
        "exit_quantiles": [0.8, 0.6],
        "history_limit": 100_000,
    }
    assert ran.wire.answers[-1]["confidence"] == 0.8  # the saved confidence, not 95 %


def test_history_intraday_flat_by_and_typed_values_win(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    draw(api, "1h", 5, 1.01, 0.995)
    argv = ("AAPL", "--interval", "1h", "--h", "5", "--setup", "orb")
    body = sent(skill(api, "chartlab-history", *argv), "POST", "/setup-history")
    assert body["flat_by"] == "15:30"  # `flatByOf(clock)` on intraday bars
    assert body["setup"] == {"kind": "orb", "minutes": 20, "level": None, "strategy": None}
    typed = ("--minutes", "30", "--cost-pct", "0.2", "--slippage-bps", "5", "--flat-by", "15:00")
    body = sent(skill(api, "chartlab-history", *argv, *typed), "POST", "/setup-history")
    assert body["setup"]["minutes"] == 30
    assert (body["cost_pct"], body["slippage_bps"], body["flat_by"]) == (0.2, 5, "15:00")


def test_history_without_my_default_uses_the_apps_form(skill: Skill, api: TestClient) -> None:
    """No saved "my default": the form's SETUP_DEFAULTS (a 15-minute range, DT-D11), and the
    history limit left out at its default (`withHistory`)."""
    draw(api, "1h", 5, 1.01, 0.995)
    argv = ("AAPL", "--interval", "1h", "--h", "5", "--setup", "orb")
    body = sent(skill(api, "chartlab-history", *argv), "POST", "/setup-history")
    assert body["setup"]["minutes"] == 15
    assert (body["cost_pct"], body["slippage_bps"], body["spread"]) == (0.05, 0, "paid")
    assert body["exit_quantiles"] == [0.9, 0.5]
    assert body["flat_by"] is None  # the close
    assert "history_limit" not in body


# --- chartlab-odds, chartlab-why ---------------------------------------------------------------


def test_odds_and_why_send_the_odds_tabs_request(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    plan = draw(api, "1D", 30, 1.05, 0.97)
    odds = skill(api, "chartlab-odds", "AAPL", "--interval", "1D", "--h", "10")
    assert odds.code == 0, odds.out
    assert sent(odds, "POST", "/odds") == odds_request(plan, saved, "1D", 10, None)
    stated = [r["coverage"] for r in odds.wire.answers[-1]["ranges"]]
    assert sorted(set(stated)) == [0.6, 0.7]  # the saved ranges, not 80/90 %
    why = skill(api, "chartlab-why", "AAPL", "--interval", "1D", "--h", "10")
    assert why.code == 0, why.out
    assert sent(why, "POST", "/odds") == sent(odds, "POST", "/odds")
    # The why card's size is the Check tab's request after this Odds Run: DT8's span
    # (`useTradeSpan`, Same time of day off) and the Run's probability only when its origin is the
    # last closed bar (`oddsFor`): this drawing is 30 bars back, so none (the combined review).
    assert why.wire.answers[-2]["origin_last_closed"] is False
    span = {"interval": "1D", "entry_time": plan["time"], "bars": 10, "flat_by": None}
    assert sent(why, "POST", "/trade-plan/size") == size_request(
        plan, saved["day_trading"], trade=span, odds_p=None
    )
    # At NOW (11:12 New York) the last daily bar is forming: the one before is the last closed.
    draw(api, "1D", 1, 1.05, 0.97)
    forming = skill(api, "chartlab-why", "AAPL", "--interval", "1D", "--h", "10")
    assert forming.wire.answers[-2]["origin_last_closed"] is False
    last = draw(api, "1D", 2, 1.05, 0.97)
    now = skill(api, "chartlab-why", "AAPL", "--interval", "1D", "--h", "10")
    o = now.wire.answers[-2]
    assert o["origin_last_closed"] is True
    span = {"interval": "1D", "entry_time": last["time"], "bars": 10, "flat_by": None}
    assert sent(now, "POST", "/trade-plan/size") == size_request(
        last, saved["day_trading"], trade=span, odds_p=o["p"]
    )


def test_odds_intraday_flat_by(skill: Skill, api: TestClient, saved: dict[str, Any]) -> None:
    plan = draw(api, "1h", 5, 1.01, 0.995)
    ran = skill(api, "chartlab-odds", "AAPL", "--interval", "1h", "--h", "5")
    assert sent(ran, "POST", "/odds") == odds_request(plan, saved, "1h", 5, "15:30")


# --- chartlab-plan, chartlab-session -----------------------------------------------------------


def test_plan_sends_no_settings_part(skill: Skill, api: TestClient, saved: dict[str, Any]) -> None:
    """``TradePlanPanel`` without Same time of day (frontend/src/api/tradePlan.ts): no part of
    Settings, the default volatility left out."""
    plan = draw(api, "1D", 30, 1.05, 0.97)
    ran = skill(api, "chartlab-plan", "AAPL", "--interval", "1D", "--h", "10")
    assert ran.code == 0, ran.out
    assert query(ran, "/trade-plan") == {
        "symbol": ["AAPL"],
        "interval": ["1D"],
        "adjusted": ["true"],
        **{k: [str(plan[k])] for k in ("time", "entry", "target", "stop")},
        "h": ["10"],
    }


@pytest.mark.usefixtures("few")
def test_session_sends_the_session_clock(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    plan = draw(api, "1h", 5, 1.01, 0.995)
    ran = skill(api, "chartlab-session", "AAPL", "--interval", "1h", "--h", "5")
    assert ran.code == 0, ran.out
    # `useTradePlan` with Same time of day on intraday bars: Settings > Day trading > Session
    # clock's k and flat-by ('HH:MM'; left out for the close), Setup history's intraday window.
    assert query(ran, "/trade-plan") == {
        "symbol": ["AAPL"],
        "interval": ["1h"],
        "adjusted": ["true"],
        **{k: [str(plan[k])] for k in ("time", "entry", "target", "stop")},
        "h": ["5"],
        "same_time": ["true"],
        "k": ["3"],
        "recent_days": ["30"],
        "flat_by": ["15:30"],
    }
    typed = skill(
        api, "chartlab-session", "AAPL", "--interval", "1h", "--h", "5", "--k", "1",
        "--flat-by", "15:00", "--recent-days", "20",
    )  # fmt: skip
    q = query(typed, "/trade-plan")
    assert (q["k"], q["flat_by"], q["recent_days"]) == (["1"], ["15:00"], ["20"])


def test_session_refuses_typed_clock_flags_on_daily_bars(skill: Skill, api: TestClient) -> None:
    """The screen offers no clock on daily bars, so a typed --k is refused, not dropped."""
    draw(api, "1D", 30, 1.05, 0.97)
    ran = skill(api, "chartlab-session", "AAPL", "--interval", "1D", "--h", "10", "--k", "3")
    assert ran.code != 0
    assert "intraday bars only" in ran.out


# --- chartlab-orb ------------------------------------------------------------------------------


def test_orb_sends_scan_and_check(skill: Skill, api: TestClient, saved: dict[str, Any]) -> None:
    ran = skill(api, "chartlab-orb", now=NOW.timestamp())
    assert ran.code == 0, ran.out
    lists = ok(api.get("/api/watchlists"))["watchlists"]
    symbols = list(dict.fromkeys(s for sec in lists[0]["sections"] for s in sec["symbols"]))
    dt = saved["day_trading"]
    # `useScan` (frontend/src/components/useScan.ts): Settings' scan and check as saved.
    assert sent(ran, "POST", "/scan/orb") == {
        "symbols": symbols,
        "scan": dt["scan"],
        "check": dt["check"],
    }


# --- chartlab-alert-plan, chartlab-alerts ------------------------------------------------------


def test_alert_plan_sends_flat_by_and_lead(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    plan = draw(api, "5m", 3, 1.05, 0.97)
    ran = skill(api, "chartlab-alert-plan", "AAPL", "--yes")
    assert ran.code == 0, ran.out
    # `AlertMyPlan` (frontend/src/components/AlertMyPlan.tsx): the session clock's flat-by and
    # its time as saved, Settings > Day trading > Alerts' lead.
    assert sent(ran, "POST", "/alerts/plan") == {
        "symbol": "AAPL",
        "side": "long",
        "stop": plan["stop"],
        "target": plan["target"],
        "entry_time": plan["time"],
        "flat_by": "time",
        "flat_by_time": "15:30",
        "lead_min": 10,
        "stop_text": fmt(plan["stop"], "price", decimals=2),
        "target_text": fmt(plan["target"], "price", decimals=2),
    }
    typed = skill(
        api, "chartlab-alert-plan", "AAPL", "--flat-by-time", "15:00", "--lead-min", "3", "--yes"
    )
    body = sent(typed, "POST", "/alerts/plan")
    assert (body["flat_by"], body["flat_by_time"], body["lead_min"]) == ("time", "15:00", 3)


def test_a_rearm_alert_gets_the_saved_rearm(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    alert = {
        "symbol": "AAPL",
        "title": "AAPL crosses 30",
        "trigger": "rearm",
        "active": True,
        "rule": {"kind": "price", "direction": "crossing", "level": 30},
    }
    ran = skill(api, "chartlab-alerts", "add", "--body", json.dumps(alert), "--yes")
    assert ran.code == 0, ran.out
    # `AlertForm`'s body (frontend/src/components/AlertForm.tsx): a rearm alert carries
    # Settings > Day trading > Alerts' rearm %.
    assert sent(ran, "POST", "/alerts") == {**alert, "rearm_pct": 0.5}
    typed = {**alert, "rearm_pct": 1.0}
    ran = skill(api, "chartlab-alerts", "add", "--body", json.dumps(typed), "--yes")
    assert sent(ran, "POST", "/alerts") == typed  # a typed rearm % wins
    once = {**alert, "trigger": "once"}
    ran = skill(api, "chartlab-alerts", "add", "--body", json.dumps(once), "--yes")
    assert sent(ran, "POST", "/alerts") == once


# --- chartlab-journal --------------------------------------------------------------------------


def test_journal_records_the_screens_request(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    plan = draw(api, "5m", 3, 1.05, 0.97)
    record = ("record", "AAPL", "--interval", "5m", "--h", "12", "--skipped", "--confidence", "40")
    ran = skill(api, "chartlab-journal", *record, "--yes", now=NOW.timestamp())
    assert ran.code == 0, ran.out
    # `RecordDecision` (frontend/src/components/RecordDecision.tsx): the Check request
    # with DT8's span, flat-by on intraday bars, no Odds Run, the History tab never opened.
    span = {"interval": "5m", "entry_time": plan["time"], "bars": 12, "flat_by": None}
    assert sent(ran, "POST", "/journal") == {
        "size": size_request(plan, saved["day_trading"], trade=span),
        "interval": "5m",
        "adjusted": True,
        "h": 12,
        "flat_by": "15:30",
        "entered": False,
        "confidence": 40,
        "units": None,
        "note": "",
        "odds": None,
        "odds_missing": "not run on this drawing",
        "setup": {
            "kind": "level",
            "minutes": 20,
            "level": level_at(plan["entry"]),
            "strategy": None,
        },
    }


# --- chartlab-risk -----------------------------------------------------------------------------


def test_risk_sends_the_saved_var_levels(
    skill: Skill, api: TestClient, saved: dict[str, Any]
) -> None:
    ran = skill(api, "chartlab-risk", "AAPL")
    assert ran.code == 0, ran.out
    # `useRisk` (frontend/src/api/risk.ts): Settings > Calculations' VaR levels, sent only when
    # not the default three.
    assert query(ran, "/risk") == {
        "symbol": ["AAPL"],
        "interval": ["1D"],
        "adjusted": ["true"],
        "level": ["0.95", "0.99"],
    }
    assert {e["level"] for e in ran.wire.answers[-1]["estimates"]} == {0.95, 0.99}


def test_risk_leaves_the_default_levels_out(skill: Skill, api: TestClient) -> None:
    ran = skill(api, "chartlab-risk", "AAPL")
    assert "level" not in query(ran, "/risk")


# --- The History form's setup in the Odds tab, the journal's list, the news ----------------------


def test_odds_setup_without_my_default(skill: Skill, api: TestClient) -> None:
    """``SETUP_DEFAULTS``: an opening range of 15 minutes; on daily bars the level at the entry
    (``SetupHistoryPanel``: an opening range needs sessions)."""
    plan = draw(api, "1h", 5, 1.01, 0.995)
    ran = skill(api, "chartlab-odds", "AAPL", "--interval", "1h", "--h", "5")
    assert sent(ran, "POST", "/odds")["setup"] == {
        "kind": "orb",
        "minutes": 15,
        "level": None,
        "strategy": None,
    }
    assert "history_limit" not in sent(ran, "POST", "/odds")
    ran = skill(api, "chartlab-odds", "AAPL", "--interval", "1D", "--h", "5")
    assert sent(ran, "POST", "/odds")["setup"] == {
        "kind": "level",
        "minutes": 15,
        "level": level_at(plan["entry"]),
        "strategy": None,
    }


def test_odds_setup_of_a_strategy_default(skill: Skill, api: TestClient) -> None:
    """A strategy "my default": the first of the catalog, saved ones then Python files."""
    document = ok(api.get("/api/settings"))
    mine = {"setup": "strategy", "minutes": 15, "cost_pct": 0.05, "slippage_bps": 0}
    change = {"my_defaults": {"setup_history": {**mine, "spread": "paid"}}}
    settings = merged(document["settings"], change)
    ok(api.put("/api/settings", json={"revision": document["revision"], "settings": settings}))
    draw(api, "1D", 30, 1.05, 0.97)
    ran = skill(api, "chartlab-odds", "AAPL", "--interval", "1D", "--h", "10")
    catalog = ok(api.get("/api/strategies"))
    first = [("saved", s["name"]) for s in catalog["saved"]]
    first += [("python", f["module"]) for f in catalog["python"]]
    setup = sent(ran, "POST", "/odds")["setup"]
    assert setup["strategy"] == {"source": first[0][0], "name": first[0][1]}


def test_journal_list_sends_its_knobs(skill: Skill, api: TestClient, saved: dict[str, Any]) -> None:
    ran = skill(api, "chartlab-journal", "list")
    assert ran.code == 0, ran.out
    # `useJournal` (frontend/src/api/journal.ts): Settings > Day trading > Journal's knobs and
    # Setup history's confidence.
    assert query(ran, "/journal") == {
        "bins": ["10"],
        "min_bin": ["5"],
        "min_brier": ["20"],
        "confidence": ["0.8"],
    }


def test_news_lists_the_saved_bars(skill: Skill, api: TestClient) -> None:
    """`useNews` (frontend/src/api/news.ts): Settings > Day trading > News' bars listed."""
    ran = skill(api, "chartlab-news", "AAPL")
    assert query(ran, "/news")["limit"] == ["30"]
    assert query(skill(api, "chartlab-news", "AAPL", "--limit", "5"), "/news")["limit"] == ["5"]


def test_near_points_past_far_points_fall_back_as_the_screen() -> None:
    """``sanitizeKnobs`` (DT17, A10): near equal to far is kept with every knob; near past far
    falls back to the pair's defaults only."""
    s = AppSettings().model_dump(mode="json")
    s["day_trading"]["setup_history"] |= {"near_points": 10, "far_points": 10, "confidence": 0.9}
    s["day_trading"]["session_clock"]["flat_by"] = "time"
    parts = ca.screen_parts(s, "setup-history", "5m")
    assert parts["settings"]["confidence"] == 0.9
    assert (parts["settings"]["near_points"], parts["settings"]["far_points"]) == (10, 10)
    s["day_trading"]["setup_history"] |= {"near_points": 20, "far_points": 15}
    knobs = ca.screen_parts(s, "setup-history", "5m")["settings"]
    assert knobs["confidence"] == 0.9
    pair = (ca.SETUP_KNOBS["near_points"], ca.SETUP_KNOBS["far_points"])
    assert (knobs["near_points"], knobs["far_points"]) == pair
    assert ca.screen_parts(s, "session", "5m")["recent_days"] == 60
    assert ca.screen_parts(s, "session", "1D") == {}  # no Same time of day on daily bars
    assert ca.screen_parts(s, "odds", "1M")["flat_by"] is None  # a month is not intraday


def test_the_copied_defaults_are_the_apps() -> None:
    """The skills' copies of the screen's defaults, against the backend's (the frontend's
    copies are checked against the same models by its own tests)."""
    assert SetupHistorySettings().model_dump() == ca.SETUP_KNOBS
    assert ca.HISTORY_BARS == models.HISTORY_BARS
    assert list(calc.VAR_LEVELS) == ca.VAR_LEVELS
    fields = SetupHistoryRequest.model_fields
    assert {
        "setup": "orb",
        "minutes": SetupSpec.model_fields["minutes"].default,
        "cost_pct": fields["cost_pct"].default,
        "slippage_bps": fields["slippage_bps"].default,
        "spread": fields["spread"].default,
    } == ca.SETUP_FORM
