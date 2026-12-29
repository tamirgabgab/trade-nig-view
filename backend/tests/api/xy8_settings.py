"""The settings fields added after the snapshots (XY8's Chat task, UT2's rail in General, SA1's
recent symbols and last styles in Tools, UT4's notification centre days, UT5's last look at Today,
DEF12 and DEF13's knobs):
the snapshot tests take them out of the document, checked at their defaults, then compare the rest
as before."""

from __future__ import annotations

from typing import Any

from app.models.settings import AppSettings


def without_xy8(settings: dict[str, Any]) -> dict[str, Any]:
    default = AppSettings()
    assert settings["claude"].pop("chat") == default.claude.chat.model_dump(mode="json")
    assert settings["general"].pop("rail") == default.general.rail.model_dump(mode="json")
    assert settings["general"].pop("quick_look") is True  # QW6
    assert settings["general"].pop("strip") == default.general.strip.model_dump(mode="json")  # QW6
    assert settings["tools"].pop("recent_symbols") == []
    assert settings["tools"].pop("last_style") == {}
    assert settings["notifications"].pop("inbox_days") == default.notifications.inbox_days  # UT4
    assert settings["general"].pop("today_seen") is None  # UT5
    today = default.general.today.model_dump(mode="json")
    assert settings["general"].pop("today") == today  # DH6
    assert settings["general"].pop("planner_seen") == []  # UT7
    assert settings.pop("portfolio") == default.portfolio.model_dump(mode="json")  # XY14, XY15
    assert settings["privacy"].pop("portfolio_tools") is False  # XY16
    assert settings["privacy"].pop("hide_amounts") is False  # QW5
    if "planner" in settings:  # TY0's default objective, and RM0's loss rules
        for name in ("objective", "losses"):
            now = getattr(default.planner, name).model_dump(mode="json")
            assert settings["planner"].pop(name) == now
        assert settings["planner"].pop("study_nominal") is False  # ES7
    if "equity" in settings:
        assert settings["equity"].pop("linkage") == "currency"  # ES7
    return without_def12(settings)


#: DEF12 and DEF13's fields (ADR 0188), UT8's navigator, LK9b's lanes and ER6's look, by section;
#: each at today's value.
DEF12_FIELDS = {
    "chart": ["profile", "navigator", "lane_style"],  # UT8's and LK9b's: the chart snapshots'
    "dates": ["ics_event_min", "ics_months"],
    "market_data": ["background_min"],
    "claude": ["chat_kept", "chat_proposals", "chat_research_a_day", "chat_tool_calls"],
    "tools": ["recent_symbols_kept", "lanes"],
    # ER6's and QW1's
    "appearance": ["page_backdrop", "terminal_mode", "gain_color", "loss_color"],
    "quant": [
        "agent_max_atoms",
        "agent_pair_share",
        "board_bins",
        "break_min_rows",
        "factor_min_days",
        "factor_t",
        "seasonality_alpha",
        "seasonality_min_n",
        "seasonality_turn_days",
    ],
}


def without_def12(settings: dict[str, Any]) -> dict[str, Any]:
    """Takes DEF12 and DEF13's fields (and XY16's and ER3's) out of the sections the document has,
    checked at their defaults; ER3's default accent reads as the blue the snapshots hold."""
    default = AppSettings().model_dump(mode="json")
    for section, names in DEF12_FIELDS.items():
        if section in settings:
            for name in names:
                assert settings[section].pop(name) == default[section][name], (section, name)
    if "calculations" in settings:  # BT1: idle cash earns the rate, whose default was 0 before it
        calc = settings["calculations"]
        added = (calc.pop("cash_interest"), calc.pop("risk_fall_pct"), calc["risk_free_pct"])
        assert added == (True, 50, 2)
        assert calc.pop("passport_keep_pct") == 50  # BT3: a robustness check's threshold
        calc["risk_free_pct"] = 0
    if "general" in settings:  # BT5: Agents opens on Home, on Recommendations before it
        tabs = settings["general"]["start_tabs"]
        assert tabs["agents"] == "home"
        tabs["agents"] = "recommendations"
    if "chart" in settings:  # XY16's real trades on the chart and QW3's alert lines
        marks = settings["chart"]["marks"]
        assert (marks.pop("ledger"), marks.pop("ledger_off")) == (True, [])
        assert marks.pop("alerts") is True
    if "appearance" in settings:  # ER3: Follow Windows, and the default accent (blue before it)
        look = settings["appearance"]
        follow = (look.pop("follow_system"), look.pop("day_theme"), look.pop("night_theme"))
        assert follow == (False, "light", "dark")
        assert look["accent"] == "theme"
        look["accent"] = "blue"
    return settings
