"""Every Claude skill (DT15, ADR 0136) run offline against the app's own ``TestClient`` on the
synthetic e2e universe (the planner on the test fixtures), on a fixed clock: each script's text,
that every number it prints is the response's (written by ``app.display.fmt``, nothing
recomputed), that ``--json`` prints the answers as they are, and that a write goes out only with
``--yes``, only through its endpoint, the journal append-only and the agents untouched."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.data.cache.news_cache import NewsCache
from app.data.news import Headline
from app.display import fmt
from app.models.bars import date_to_ts
from tests.skills.conftest import NOW, SKILLS_DIR, Ran
from tests.skills.test_skills import frontmatter

Skill = Callable[..., Ran]


def ok(response: Any) -> Any:
    assert response.status_code == 200, response.text
    return response.json()


def seconds(t: str | int) -> int:
    return date_to_ts(date.fromisoformat(t)) if isinstance(t, str) else t


def draw(api: TestClient, interval: str, back: int, up: float, down: float) -> dict[str, Any]:
    """A Trade plan drawing on AAPL at the close ``back`` bars from the end, as the chart has it."""
    bars = ok(api.get("/api/bars", params={"symbol": "AAPL", "interval": interval}))["bars"]
    t, close = seconds(bars[-back]["time"]), bars[-back]["close"]
    plan = {"time": t, "entry": close, "target": close * up, "stop": close * down}
    points = [
        {"time": t, "price": plan["entry"]},
        {"time": t + 3600, "price": plan["target"]},
        {"time": t, "price": plan["stop"]},
    ]
    document = ok(api.get("/api/drawings/AAPL"))
    ok(
        api.put(
            "/api/drawings/AAPL",
            json={
                "revision": document["revision"],
                "drawings": [{"id": "plan", "type": "trade_plan", "points": points}],
            },
        )
    )
    return plan


def shows(out: str, value: float | None, kind: str, **opts: Any) -> None:
    """The number is printed as the screen writes it (the response's value, not another)."""
    text = fmt(value, kind, **opts)  # type: ignore[arg-type]
    assert text in out, f"{text!r} not in the output"


def answered(ran: Ran, method: str, path: str) -> list[Any]:
    """Every answer to the skill's ``method path`` requests, in order."""
    return [
        a
        for (m, u, _), a in zip(ran.wire.calls, ran.wire.answers, strict=True)
        if (m, u.split("?")[0]) == (method, path)
    ]


def sent(ran: Ran, method: str, path: str) -> Any:
    """The body of the skill's last ``method path`` request."""
    return next(b for m, u, b in reversed(ran.wire.calls) if (m, u.split("?")[0]) == (method, path))


def as_json(skill: Skill, api: TestClient, *argv: str) -> None:
    """``--json`` prints what crossed the wire, as it is."""
    ran = skill(api, *argv, "--json", now=NOW.timestamp())
    assert ran.code == 0, ran.out
    printed = json.loads(ran.out)
    assert [p["response"] for p in printed] == ran.wire.answers


# --- DT15a ---------------------------------------------------------------------------------------


def test_plan(skill: Skill, api: TestClient) -> None:
    draw(api, "1D", 30, 1.05, 0.97)
    ran = skill(api, "chartlab-plan", "AAPL", "--interval", "1D", "--h", "10")
    assert ran.code == 0, ran.out
    s = ran.wire.answers[-1]["summary"]
    shows(ran.out, s["p_fill"], "fraction")
    shows(ran.out, s["p_target"], "fraction")
    shows(ran.out, s["ev_r"], "ratio", signed=True)
    shows(ran.out, s["kelly"], "fraction")
    shows(ran.out, ran.wire.answers[-1]["calibration"]["brier"], "stat")
    assert "from the drawing" in ran.out
    assert "a plan, not a guarantee" in ran.out
    assert "not investment advice" in ran.out
    as_json(skill, api, "chartlab-plan", "AAPL", "--interval", "1D", "--h", "10")


def test_plan_typed_prices_override_the_drawing(skill: Skill, api: TestClient) -> None:
    plan = draw(api, "1D", 30, 1.05, 0.97)
    ran = skill(
        api,
        "chartlab-plan",
        "AAPL",
        "--interval",
        "1D",
        "--h",
        "10",
        "--stop",
        str(plan["entry"] * 0.98),
    )
    assert ran.code == 0, ran.out
    method, url, _ = ran.wire.calls[-1]
    assert (method, url.split("?")[0]) == ("GET", "/trade-plan")
    assert f"stop={plan['entry'] * 0.98}" in url
    assert f"target={plan['target']}" in url


def test_plan_says_which_values_were_typed(skill: Skill, api: TestClient) -> None:
    plan = draw(api, "1D", 30, 1.05, 0.97)
    some = skill(
        api, "chartlab-plan", "AAPL", "--interval", "1D", "--h", "10", "--stop", str(plan["stop"])
    )
    assert "from the drawing (typed: stop):" in some.out
    typed = [f"--{k}={plan[k]}" for k in ("entry", "target", "stop")]
    every = skill(
        api,
        "chartlab-plan",
        "AAPL",
        "--interval",
        "1D",
        "--h",
        "10",
        f"--time={plan['time']}",
        *typed,
    )
    assert "from typed values:" in every.out
    day = skill(
        api,
        "chartlab-plan",
        "AAPL",
        "--interval",
        "1D",
        "--h",
        "10",
        "--time",
        datetime.fromtimestamp(plan["time"], UTC).date().isoformat(),
    )
    assert day.code == 0, day.out  # a typed day is its UTC midnight, as the chart's bars
    assert f"time={plan['time']}" in day.wire.calls[-1][1]


def test_plan_without_a_drawing_says_what_to_type(skill: Skill, api: TestClient) -> None:
    ran = skill(api, "chartlab-plan", "AAPL", "--interval", "1D", "--h", "10")
    assert ran.code == 1
    assert ran.out.startswith(
        "No Trade plan drawing on AAPL: draw one on the chart, or type --time"
    )


def test_scan(skill: Skill, api: TestClient) -> None:
    # Named: Default and Sectors are seeded in one go, and "the newest" breaks a tie within the
    # store's one-second stamp by name, so a slow runner got Sectors (8 rows on Windows CI).
    ran = skill(
        api,
        "chartlab-scan",
        "breakout_weekly_trend",
        "--profile",
        "position",
        "--watchlist",
        "Default",
    )
    assert ran.code == 0, ran.out
    rows = ran.wire.answers[-1]["rows"]
    assert len(rows) == 6  # the e2e Default watchlist
    for r in rows:
        assert f"| {r['symbol']} |" in ran.out
        shows(ran.out, r["volatility_percentile"], "count")
    assert "not a buy" in ran.out


def test_brief(skill: Skill, api: TestClient) -> None:
    # Named, as test_scan: "the newest" can be Sectors (8 symbols) when the two share a stamp.
    ran = skill(api, "chartlab-brief", "--watchlist", "Default", now=NOW.timestamp())
    assert ran.code == 0, ran.out
    (quotes,) = answered(ran, "GET", "/quotes")
    for q in quotes:
        shows(ran.out, q["change_pct"], "percent", signed=True)
        assert f"the close of {q['time']}" in ran.out  # a daily quote's age: its close
    regimes = answered(ran, "GET", "/regime")
    assert len(regimes) == 6
    for r in regimes:
        shows(ran.out, r["p_bootstrap"], "stat")


def test_backtest_counts_its_trials(skill: Skill, api: TestClient) -> None:
    ran = skill(api, "chartlab-backtest", "breakout_weekly_trend", "AAPL", "--profile", "position")
    assert ran.code == 0, ran.out
    b, luck = ran.wire.answers[-2], ran.wire.answers[-1]
    # BT1: Settings' rate, paid on idle cash, as the Strategy tab sends it.
    assert (b["calc"]["risk_free_pct"], b["calc"]["cash_interest"]) == (2, True)
    assert "2.00% a year, which idle cash earns." in ran.out
    shows(ran.out, b["strategy"]["total_return"], "fraction", signed=True)
    shows(ran.out, b["buy_and_hold"]["sharpe"], "ratio")
    shows(ran.out, luck["deflated_sharpe"], "ratio")
    assert f"Deflated Sharpe over the {luck['trials']} configurations" in ran.out
    assert "counted among those trials" in ran.out


def test_risk(skill: Skill, api: TestClient) -> None:
    ran = skill(api, "chartlab-risk", "AAPL")
    assert ran.code == 0, ran.out
    vol, risk = ran.wire.answers[-2], ran.wire.answers[-1]
    shows(ran.out, vol["horizons"][0]["current"], "fraction")
    shows(ran.out, risk["estimates"][0]["var"], "fraction")
    shows(ran.out, risk["estimates"][0]["es"], "fraction")
    shows(ran.out, risk["backtests"][0]["z2_p"], "stat")


def test_agents_read_only(skill: Skill, api: TestClient) -> None:
    ran = skill(api, "chartlab-agents")
    assert ran.code == 0, ran.out
    assert [c[0] for c in ran.wire.calls] == ["GET"] * len(ran.wire.calls)
    assert ran.out.count("## The ") == 4  # every profile's board


def test_planner(skill: Skill, client: TestClient) -> None:
    body = {
        "assets": [{"symbol": "AAA"}],
        "use_fx": False,
        "deposits": [{"date": "2026-01-26", "amount": 1010}],
        "end": "2026-02-20",
        "taxes": {"gains_pct": 0, "dividend_pct": 0},
    }
    ran = skill(client, "chartlab-planner", "market", "--body", json.dumps(body))
    assert ran.code == 0, ran.out
    summary = ran.wire.answers[-1]["summary"]
    rate = ran.wire.answers[-1]["usd_ils_last"]
    shows(ran.out, summary["net_value"], "money", currency="₪", rate=rate, brackets=True)
    shows(ran.out, summary["xirr_net"], "fraction")
    assert ran.wire.calls[-1] == ("POST", "/planner/market", body)  # the request as built


# --- The alerts (writes) -------------------------------------------------------------------------


def test_alerts_write_only_with_yes(skill: Skill, api: TestClient) -> None:
    alert = {"symbol": "AAPL", "title": "AAPL crosses 30", "rule": {"kind": "price", "level": 30}}
    dry = skill(api, "chartlab-alerts", "add", "--body", json.dumps(alert))
    assert dry.code == 0
    assert dry.out.startswith("Nothing was sent")
    assert ok(api.get("/api/alerts"))["alerts"] == []
    added = skill(api, "chartlab-alerts", "add", "--body", json.dumps(alert), "--yes")
    (saved,) = ok(api.get("/api/alerts"))["alerts"]
    assert f"Added {saved['id']}" in added.out
    skill(api, "chartlab-alerts", "pause", saved["id"], "--yes")
    assert ok(api.get("/api/alerts"))["alerts"][0]["active"] is False
    skill(api, "chartlab-alerts", "resume", saved["id"], "--yes")
    assert ok(api.get("/api/alerts"))["alerts"][0]["active"] is True
    listed = skill(api, "chartlab-alerts", "list")
    assert saved["id"] in listed.out
    assert "AAPL crosses 30" in listed.out
    assert skill(api, "chartlab-alerts", "delete", saved["id"]).out.startswith("Nothing was sent")
    assert len(ok(api.get("/api/alerts"))["alerts"]) == 1
    skill(api, "chartlab-alerts", "delete", saved["id"], "--yes")
    assert ok(api.get("/api/alerts"))["alerts"] == []


# --- DT15b ---------------------------------------------------------------------------------------


@pytest.mark.usefixtures("few")
def test_session(skill: Skill, api: TestClient) -> None:
    draw(api, "1h", 5, 1.01, 0.995)
    ran = skill(api, "chartlab-session", "AAPL", "--interval", "1h", "--h", "5", "--k", "1")
    assert ran.code == 0, ran.out
    answer = ran.wire.answers[-1]
    assert "same_time=true" in ran.wire.calls[-1][1]
    assert "k=1" in ran.wire.calls[-1][1]
    shows(ran.out, answer["summary"]["p_flat"], "fraction")
    shows(ran.out, answer["clock"]["bars_left"], "count")
    for price in answer["summary"]["flat_fan"]:
        shows(ran.out, price, "price", decimals=2)


def test_history_counts_a_trial(skill: Skill, api: TestClient) -> None:
    draw(api, "1D", 30, 1.05, 0.97)
    argv = ("AAPL", "--interval", "1D", "--h", "10", "--setup", "level", "--level", "22")
    ran = skill(api, "chartlab-history", *argv)
    assert ran.code == 0, ran.out
    r = ran.wire.answers[-1]
    shows(ran.out, r["all"]["hit"], "fraction")
    shows(ran.out, r["all"]["break_even"], "fraction")
    shows(ran.out, r["all"]["mean_net"], "ratio", signed=True)
    shows(ran.out, r["baseline"]["n"], "count")
    assert f"m = {r['trials']} configurations tried on AAPL" in ran.out
    again = skill(api, "chartlab-history", *argv)  # the same configuration is not counted again
    assert again.wire.answers[-1]["trials"] == r["trials"]


def test_size_and_check(skill: Skill, api: TestClient) -> None:
    draw(api, "5m", 3, 1.05, 0.97)
    size = skill(api, "chartlab-size", "AAPL", now=NOW.timestamp())
    assert size.code == 0, size.out
    s = size.wire.answers[-1]
    shows(size.out, s["units"], "count")
    shows(size.out, s["reward_risk"], "ratio")
    for row in s["rows"]:
        shows(size.out, row["money"], "money", currency="$")
    check = skill(api, "chartlab-check", "AAPL", now=NOW.timestamp())
    c = check.wire.answers[-1]["check"]
    assert ("**PASS**" if c["passed"] else "**BLOCK**") in check.out
    shows(check.out, c["loss"], "money", currency="$")
    shows(check.out, c["day_risk"], "money", currency="$")
    # The skills send what the Check tab sends before a History Run.
    assert size.wire.calls[-1][2] == check.wire.calls[-1][2]
    assert ok(api.get("/api/day-entries")) == []  # read only: nothing added to today's entries


def test_orb(skill: Skill, api: TestClient) -> None:
    ran = skill(api, "chartlab-orb", now=NOW.timestamp())
    assert ran.code == 0, ran.out
    (r,) = answered(ran, "POST", "/scan/orb")
    settings = ran.wire.answers[0]["settings"]["day_trading"]
    assert sent(ran, "POST", "/scan/orb")["scan"] == settings["scan"]  # Settings > Day trading's
    assert sent(ran, "POST", "/scan/orb")["check"] == settings["check"]
    for row in r["rows"]:
        shows(ran.out, row["level"], "price", decimals=2)
    assert f"Partial: {r['no_data']} symbols could not be read." in ran.out
    assert r["survivorship"] in ran.out


def test_alert_plan_three_alerts_after_yes(skill: Skill, api: TestClient) -> None:
    draw(api, "5m", 3, 1.05, 0.97)
    dry = skill(api, "chartlab-alert-plan", "AAPL")
    assert dry.out.startswith("Nothing was sent. With --yes this sends POST /api/alerts/plan")
    assert ok(api.get("/api/alerts"))["alerts"] == []
    sent = skill(api, "chartlab-alert-plan", "AAPL", "--yes")
    assert sent.code == 0, sent.out
    assert len(ok(api.get("/api/alerts"))["alerts"]) == 3
    assert [c[:2] for c in sent.wire.calls if c[0] != "GET"] == [("POST", "/alerts/plan")]


def test_news_reads_and_marks_nothing(skill: Skill, api: TestClient, tmp_path: Any) -> None:
    friday_noon = int(datetime(2026, 11, 20, 17, tzinfo=UTC).timestamp())
    headline = Headline(
        friday_noon,
        friday_noon,
        "Acme CEO Resigns After SEC Probe",
        "benzinga",
        "https://x/1",
        ("AAPL",),
    )
    NewsCache(tmp_path / "data" / "bars.db").store(
        ["AAPL"], date_to_ts(date(2026, 10, 1)), date_to_ts(date(2026, 11, 21)), [headline]
    )
    ran = skill(api, "chartlab-news", "AAPL", now=NOW.timestamp())  # New: within the days back
    assert ran.code == 0, ran.out
    n = ran.wire.answers[1]
    (h,) = [h for b in n["bars"] for h in b["headlines"]]
    assert "| new | Acme CEO Resigns After SEC Probe |" in ran.out  # never looked: all new
    assert ", ".join(h["tags"]) in ran.out
    assert "no date entered" in ran.out
    assert ok(api.get("/api/news", params={"symbol": "AAPL"}))["seen"] is None  # no mark moved


def test_odds_and_why(skill: Skill, api: TestClient) -> None:
    draw(api, "1D", 30, 1.05, 0.97)
    odds = skill(api, "chartlab-odds", "AAPL", "--interval", "1D", "--h", "10")
    assert odds.code == 0, odds.out
    o = odds.wire.answers[-1]
    shows(odds.out, o["p"], "fraction")
    shows(odds.out, o["brier"], "stat")
    shows(odds.out, o["skill_low"], "stat")  # DT17, D12
    for s in o["sources"]:  # D7: each beside the constant on its own rows
        shows(odds.out, s["brier_constant"], "stat")
    verdict = {True: "It beats", False: "It does not beat", None: "Cannot tell yet"}
    assert verdict[o["beats_constant"]] in odds.out
    shows(odds.out, o["break_even"], "fraction")
    for r in o["ranges"]:
        shows(odds.out, r["coverage"], "fraction")
    why = skill(api, "chartlab-why", "AAPL", "--interval", "1D", "--h", "10")
    assert why.code == 0, why.out
    e = why.wire.answers[-2]["explain"]
    shows(why.out, e["log_odds"], "ratio", signed=True)
    shows(why.out, e["threshold"], "fraction")
    for limit in why.wire.answers[-1]["explain"]["limits"]:
        shows(why.out, limit["units_raw"], "number")
    assert why.wire.answers[-2] == o  # the same Run: the odds the Odds tab shows


def test_journal_append_only_and_the_agents_untouched(skill: Skill, api: TestClient) -> None:
    draw(api, "5m", 3, 1.05, 0.97)
    agents_before = (ok(api.get("/api/accounts")), ok(api.get("/api/agents")))
    record = ("record", "AAPL", "--interval", "5m", "--h", "12", "--skipped", "--confidence", "40")
    dry = skill(api, "chartlab-journal", *record, now=NOW.timestamp())
    assert dry.out.startswith("Nothing was sent. With --yes this sends POST /api/journal")
    assert ok(api.get("/api/journal"))["entries"] == []
    first = skill(api, "chartlab-journal", *record, "--yes", now=NOW.timestamp())
    assert first.code == 0, first.out
    (entry,) = ok(api.get("/api/journal"))["entries"]
    body = sent(first, "POST", "/journal")
    assert body["odds"] is None
    assert body["odds_missing"] == "not run on this drawing"
    assert body["confidence"] == 40
    assert body["entered"] is False
    # A second decision is added beside the first, which never changes.
    skill(api, "chartlab-journal", *record, "--yes", now=NOW.timestamp())
    entries = ok(api.get("/api/journal"))["entries"]
    assert len(entries) == 2
    assert entries[1]["decision"] == entry["decision"]
    skill(api, "chartlab-journal", "note", entry["id"], "--text", "late fill", "--yes")
    skill(api, "chartlab-journal", "void", entry["id"], "--text", "typed the wrong stop", "--yes")
    kept = next(e for e in ok(api.get("/api/journal"))["entries"] if e["id"] == entry["id"])
    assert kept["decision"] == entry["decision"]  # a recorded value never moves
    assert [n["text"] for n in kept["notes"]] == ["late fill"]
    assert kept["void"]["text"] == "typed the wrong stop"
    listed = skill(api, "chartlab-journal", "list")
    assert "void: typed the wrong stop" in listed.out
    assert "40%" in listed.out
    assert (ok(api.get("/api/accounts")), ok(api.get("/api/agents"))) == agents_before


# --- The review's gaps (F5, F9, F10, F13, F14, F19) ----------------------------------------------


def minutes_old(seconds: float) -> str:
    """The skill's "as of <the clock minus the age>, <n> min old" on the fixed clock."""
    at = datetime.fromtimestamp(NOW.timestamp() - seconds, UTC).strftime("%Y-%m-%d %H:%M UTC")
    return f"as of {at}, {fmt(seconds // 60, 'count')} min old"


def test_check_warns_of_earnings_inside_the_trade(skill: Skill, api: TestClient) -> None:
    """F5: with the drawing's width in bars, the check sends DT8's span as the Check tab."""
    plan = draw(api, "5m", 3, 1.05, 0.97)
    ok(api.put("/api/earnings/AAPL", json={"date": "2026-11-20", "when": "after_close"}))
    argv = ("chartlab-check", "AAPL", "--interval", "5m", "--h", "100")
    ran = skill(api, *argv, now=NOW.timestamp())
    assert ran.code == 0, ran.out
    span = {"interval": "5m", "entry_time": plan["time"], "bars": 100, "flat_by": None}
    assert sent(ran, "POST", "/trade-plan/size")["trade"] == span
    reasons = ran.wire.answers[-1]["check"]["reasons"]
    (reason,) = [r for r in reasons if r["code"] == "earnings"]
    assert reason["text"] == "Earnings inside the trade: 2026-11-20, after the close"
    assert f"| warn | {reason['text']} | {reason['fix']} |" in ran.out
    plain = skill(api, "chartlab-check", "AAPL", now=NOW.timestamp())
    assert sent(plain, "POST", "/trade-plan/size")["trade"] is None
    assert "Earnings not checked: type --interval and --h" in plain.out
    half = skill(api, "chartlab-check", "AAPL", "--interval", "5m")
    assert (half.code, half.wire.calls) == (1, [])
    assert half.out.startswith("--interval and --h go together")


def test_news_marks_new_only_within_the_days_back(
    skill: Skill, api: TestClient, tmp_path: Any
) -> None:
    """F9: New as the screen's ``isNew``: after ``seen`` and within Settings' days back (7)."""
    old = int(datetime(2026, 9, 18, 17, tzinfo=UTC).timestamp())
    recent = int(datetime(2026, 11, 20, 17, tzinfo=UTC).timestamp())
    headlines = [
        Headline(t, t, text, "benzinga", f"https://x/{t}", ("AAPL",))
        for t, text in ((old, "Two Months Ago"), (recent, "This Week"))
    ]
    NewsCache(tmp_path / "data" / "bars.db").store(
        ["AAPL"], date_to_ts(date(2026, 9, 1)), date_to_ts(date(2026, 11, 21)), headlines
    )
    ran = skill(api, "chartlab-news", "AAPL", now=NOW.timestamp())
    assert ran.code == 0, ran.out
    assert ran.wire.answers[1]["seen"] is None
    assert "| new | This Week |" in ran.out
    assert "| — | Two Months Ago |" in ran.out


def test_a_validation_error_names_the_field(skill: Skill, api: TestClient) -> None:
    """F10: a 422's ``errors`` are printed, each field with its message."""
    draw(api, "1h", 5, 1.01, 0.995)
    argv = ("AAPL", "--interval", "1h", "--h", "5", "--flat-by", "9:30")
    ran = skill(api, "chartlab-session", *argv)
    assert ran.code == 1
    (error,) = ran.wire.answers[-1]["errors"]  # the 422's problem+json
    assert ran.out == (
        "ChartLab refused it: Unprocessable Content: Request validation failed "
        f"({'.'.join(map(str, error['loc']))}: {error['msg']})\n"
    )
    assert "flat_by" in ran.out


def test_size_and_check_with_typed_values_and_no_drawing(skill: Skill, api: TestClient) -> None:
    """F13: no drawing, every value typed (``--time`` included, as the refusal asks for it)."""
    bars = ok(api.get("/api/bars", params={"symbol": "AAPL", "interval": "5m"}))["bars"]
    t, close = seconds(bars[-3]["time"]), bars[-3]["close"]
    typed = ("--entry", str(close), "--stop", str(close * 0.97), "--target", str(close * 1.05))
    for name in ("chartlab-size", "chartlab-check"):
        refused = skill(api, name, "AAPL", *typed)
        assert refused.out.startswith("No Trade plan drawing on AAPL: draw one on the chart, or ")
        assert "type --time." in refused.out
        ran = skill(api, name, "AAPL", *typed, "--time", str(t), now=NOW.timestamp())
        assert ran.code == 0, ran.out
        assert "from typed values:" in ran.out
        assert "--time" in frontmatter(name)["argument-hint"]
        assert "`--time`" in (SKILLS_DIR / name / "SKILL.md").read_text("utf-8")


def test_check_prints_the_fresh_price_beside_its_own_age(skill: Skill, api: TestClient) -> None:
    """F14: the age follows the fresh price, never the price the trade is sized at."""
    draw(api, "5m", 3, 1.05, 0.97)
    for name in ("chartlab-check", "chartlab-size"):
        ran = skill(api, name, "AAPL", now=NOW.timestamp())
        assert ran.code == 0, ran.out
        s = ran.wire.answers[-1]
        fresh = s["fresh"]
        price = fmt(fresh["price"], "price", decimals=2)
        age = minutes_old(fresh["age_s"])
        assert f"resh price {price} ({fresh['source']}, {age}" in ran.out  # F19: its clock time
        assert (
            f"{fmt(s['price'], 'price', decimals=2)} ({fmt(fresh['age_s'] // 60, 'count')}"
            not in (ran.out)
        )


def test_orb_ages_carry_the_bars_time(skill: Skill, api: TestClient) -> None:
    """F19: each age beside the time of the bar it is the age of (``last_time``)."""
    # Named, as test_scan: "the newest" can be Sectors on a slow runner, with no intraday bars.
    ran = skill(api, "chartlab-orb", "--watchlist", "Default", now=NOW.timestamp())
    assert ran.code == 0, ran.out
    (r,) = answered(ran, "POST", "/scan/orb")
    timed = [x for x in r["rows"] if x["last_time"] is not None]
    assert timed
    for x in timed:
        at = datetime.fromtimestamp(x["last_time"], UTC).strftime("%Y-%m-%d %H:%M UTC")
        assert f"| {fmt(x['age_s'] // 60, 'count')} min old (the bar of {at}) |" in ran.out


def test_journal_with_odds_freezes_none_off_the_last_closed_bar(
    skill: Skill, api: TestClient
) -> None:
    """The combined review of DT16 and DT17: an Odds Run of an older entry is not frozen, and the
    skill says what the journal kept, as the Check tab does."""
    draw(api, "1D", 30, 1.05, 0.97)
    record = ("record", "AAPL", "--interval", "1D", "--h", "10", "--skipped", "--confidence", "40")
    ran = skill(api, "chartlab-journal", *record, "--with-odds", "--yes", now=NOW.timestamp())
    assert ran.code == 0, ran.out
    body = sent(ran, "POST", "/journal")
    assert body["odds"] is None
    assert body["odds_missing"] == "the drawing's entry is not the last closed bar"
    assert body["size"]["odds_p"] is None
    assert "frozen with it: none (the drawing's entry is not the last closed bar)" in ran.out
