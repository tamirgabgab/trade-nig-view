"""The Claude skills (DT15, ADR 0136) without the app: each ``SKILL.md``'s frontmatter, every
endpoint a script names against the OpenAPI schema and the read and write allowlist, the number
formatter against ``app.display.fmt`` and its vectors, the loopback-only rule, and the one line a
skill says when the app is not running."""

from __future__ import annotations

import json
import re
from typing import Any, cast

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.config import REPO_ROOT
from app.display import Kind, fmt, use_settings
from app.models.settings import AppSettings
from tests.skills.conftest import SKILLS, SKILLS_DIR, ca, load, openapi

#: What a skill may read: the screens' own GETs, and the POSTs that compute (``ca.READ_POSTS``;
#: a History Run and a backtest count a trial, and a backtest is kept in Recent runs, ADR 0173).
READS = (
    frozenset(
        {
            "GET /settings",
            "GET /symbols",
            "GET /drawings/{symbol}",
            "GET /trade-plan",
            "GET /watchlists",
            "GET /strategies",
            "GET /strategies/{name}",
            "GET /quotes",
            "GET /news",
            "GET /halts",
            "GET /regime",
            "GET /earnings/{symbol}",
            "GET /alerts",
            "GET /volatility",
            "GET /risk",
            "GET /accounts",
            "GET /recommendations/{profile}",
        }
    )
    | ca.READ_POSTS
)
#: Reads that write: ``GET /journal`` joins the closed decisions' outcomes into ``app.db`` unless
#: sent with ``settle=false`` (the catalogue's journal tool sends it), so only a writing skill.
SETTLES = frozenset({"GET /journal"})
#: What a skill may write, after the user's yes (answer 9): the alerts and the decision journal.
WRITES = SETTLES | frozenset(
    {
        "POST /alerts",
        "PUT /alerts/{alert_id}",
        "DELETE /alerts/{alert_id}",
        "POST /alerts/plan",
        "POST /journal",
        "POST /journal/{decision_id}/note",
        "POST /journal/{decision_id}/void",
    }
)
#: Never called (answer 16): in-app Claude, running agents, data jobs, settings, drawings,
#: backups, today's entries, the news' seen mark and the earnings date.
NEVER = re.compile(
    r"explain|reviews|assistant|propose|/why|/run$|reconcile|accounts/update|/pause|/resume|"
    r"/retire|backfill|bars-cache|backups|day-entries|news/seen|^PUT /settings|^PUT /drawings|"
    r"^PUT /earnings|^DELETE /earnings"
)


def frontmatter(name: str) -> dict[str, Any]:
    """The ``SKILL.md`` header; every value is written as a JSON string or a bare word."""
    text = (SKILLS_DIR / name / "SKILL.md").read_text("utf-8")
    assert text.startswith("---\n")
    head = text.split("---\n")[1]
    out: dict[str, Any] = {}
    for line in head.splitlines():
        key, _, raw = line.partition(": ")
        out[key] = json.loads(raw) if raw.startswith('"') or raw in ("true", "false") else raw
    return out


def test_eighteen_skills_and_no_desk() -> None:
    assert len(SKILLS) == 18  # 8 of DT15a, 10 of DT15b (answer 1); no /chartlab-desk (answer 2)
    assert "chartlab-desk" not in SKILLS
    assert {"chartlab-earnings", "chartlab-congress"}.isdisjoint(SKILLS)  # DT9, DT10 not built


@pytest.mark.parametrize("name", SKILLS)
def test_frontmatter(name: str) -> None:
    head = frontmatter(name)
    module = load(name)
    assert head["name"] == name
    assert 40 < len(head["description"]) <= 1024
    assert head["argument-hint"]
    # A skill that writes runs only when typed (answer 10); a reading one may be chosen by Claude.
    assert head.get("disable-model-invocation", False) is bool(module.WRITES)
    body = (SKILLS_DIR / name / "SKILL.md").read_text("utf-8")
    for section in ("## When to use", "## What it reads", "## Steps", "## Rules", "## Never"):
        assert section in body
    assert 'uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS' in body
    assert ("## Writing" in body) is bool(module.WRITES)


@pytest.mark.parametrize("name", SKILLS)
def test_every_endpoint_is_in_the_schema_and_allowed(name: str) -> None:
    paths = openapi()["paths"]
    module = load(name)
    for template in module.ENDPOINTS:
        method, route = template.split(" ", 1)
        assert method.lower() in paths.get(f"/api{route}", {}), template
        assert template in READS | WRITES, template
        assert not NEVER.search(template), template
        assert template not in SETTLES or module.WRITES, template
    assert set(module.WRITES) <= WRITES - SETTLES
    assert set(module.WRITES) <= set(module.ENDPOINTS)
    # Every non-GET the script declares is either one of its writes or a computing read.
    for template in module.ENDPOINTS:
        if not template.startswith("GET "):
            assert template in module.WRITES or template in ca.READ_POSTS, template


def test_the_api_refuses_an_undeclared_call_before_sending() -> None:
    sent: list[str] = []

    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        sent.append(url)
        return 200, {}

    ca.SEND.insert(0, send)
    try:
        api = ca.Api({"GET /alerts", "POST /alerts"}, writes=set(), yes=True)
        with pytest.raises(AssertionError):
            api.call("POST /accounts/update")
        with pytest.raises(AssertionError):
            api.call("POST /alerts")  # declared, but not among the writes
        with pytest.raises(AssertionError):
            api.write("POST /alerts", body={})
    finally:
        ca.SEND.pop(0)
    assert sent == []


def test_a_write_without_yes_sends_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    def never(*_: object) -> tuple[int, Any]:
        pytest.fail("sent")

    ca.SEND.insert(0, never)
    try:
        assert (
            ca.Api({"POST /alerts"}, {"POST /alerts"}).write("POST /alerts", body={"a": 1}) is None
        )
    finally:
        ca.SEND.pop(0)
    out = capsys.readouterr().out
    assert out.startswith("Nothing was sent. With --yes this sends POST /api/alerts")
    assert '"a": 1' in out


@pytest.mark.parametrize("name", SKILLS)
def test_the_app_not_running_is_one_line(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    def down(*_: Any) -> tuple[int, Any]:
        raise ca.NotRunningError

    argv = {
        "chartlab-alerts": ["list"],
        "chartlab-journal": ["list"],
        "chartlab-planner": ["market", "--body", "{}"],
        "chartlab-scan": ["s"],
        "chartlab-backtest": ["s", "AAPL"],
        "chartlab-news": ["AAPL"],
        "chartlab-risk": ["AAPL"],
        "chartlab-history": ["AAPL", "--interval", "1D", "--h", "5", "--setup", "orb"],
    }.get(name, ["AAPL", "--interval", "1D", "--h", "5"] if name in _HORIZON else ["AAPL"])
    if name in ("chartlab-orb", "chartlab-brief", "chartlab-agents"):
        argv = []
    ca.SEND.insert(0, down)
    try:
        assert load(name).main(argv) == 3
    finally:
        ca.SEND.pop(0)
    assert capsys.readouterr().out == ca.NOT_RUNNING + "\n"


_HORIZON = {"chartlab-plan", "chartlab-session", "chartlab-odds", "chartlab-why"}


def test_a_refusal_is_its_title_and_detail(capsys: pytest.CaptureFixture[str]) -> None:
    problem = {"title": "Unprocessable Content", "detail": "AAPL: no volatility yet"}

    def refuse(*_: object) -> tuple[int, Any]:
        return 422, problem

    ca.SEND.insert(0, refuse)
    try:
        assert load("chartlab-risk").main(["AAPL"]) == 1
    finally:
        ca.SEND.pop(0)
    assert (
        capsys.readouterr().out
        == "ChartLab refused it: Unprocessable Content: AAPL: no volatility yet\n"
    )


def test_loopback_only_and_no_keys() -> None:
    """The scripts and their instructions reach 127.0.0.1 only and never touch ``.env``."""
    assert ca.BASE == "http://127.0.0.1:8000/api"
    for path in SKILLS_DIR.rglob("*"):
        if path.suffix not in (".py", ".md") or "__pycache__" in path.parts:
            continue
        text = path.read_text("utf-8")
        for host in re.findall(r"https?://([^/:\s\"'`]+)", text):
            assert host == "127.0.0.1", (path, host)
        assert "ALPACA_API" not in text, path
        if path.suffix == ".py":
            for secret in (".env", "os.environ", "getenv"):
                assert secret not in text, (path, secret)


# --- The number formatter: the twin of app.display.fmt (ADR 0105, DEF1) --------------------------

VECTORS = json.loads(
    (REPO_ROOT / "frontend" / "src" / "components" / "formatVectors.json").read_text("utf-8")
)


def doc(numbers: dict[str, Any], currency: dict[str, Any] | None = None) -> AppSettings:
    return AppSettings.model_validate({"numbers": numbers, "currency": currency or {}})


@pytest.mark.parametrize("v", VECTORS, ids=lambda v: f"{v['kind']}:{v['value']}:{v['text']}")
def test_the_formatter_writes_every_vector(v: dict[str, Any]) -> None:
    s = doc(v["settings"], v.get("currency"))
    assert ca.Formatter(s.model_dump(mode="json"))(v["value"], v["kind"], **v["opts"]) == v["text"]


DIGITS: st.SearchStrategy[dict[str, int]] = st.fixed_dictionaries(
    {"percent": st.integers(0, 2), "stat": st.integers(0, 3)}
)
KINDS = [
    "price",
    "percent",
    "fraction",
    "money",
    "ratio",
    "number",
    "bps",
    "stat",
    "fx",
    "quantity",
    "count",
    "volume",
]


@settings(max_examples=400, deadline=None)
@given(
    value=st.one_of(st.none(), st.floats(allow_nan=True, allow_infinity=True, width=64)),
    kind=st.sampled_from(KINDS),
    signed=st.booleans(),
    crypto=st.booleans(),
    decimals=st.one_of(st.none(), st.integers(0, 8)),
    currency=st.sampled_from(["", "$", "₪", "€", "GBp", "CHF"]),
    numbers=st.fixed_dictionaries(
        {
            "rounding": st.sampled_from(["halfExpand", "halfEven", "ceil", "floor", "trunc"]),
            "grouping": st.sampled_from(["comma", "space", "none"]),
            "negative": st.sampled_from(["minus", "parens", "red"]),
            "plus": st.booleans(),
            "compact": st.sampled_from(["off", "10K", "100K", "1M", "1B"]),
            "zero": st.sampled_from(["digits", "bare"]),
            "price": st.sampled_from(["tick", "fixed"]),
            "digits": DIGITS,
        }
    ),
)
@example(  # a fraction whose percent overflows to inf (the nightly search, 2026-12-18): "—"
    value=1.797693134862316e306,
    kind="fraction",
    signed=False,
    crypto=False,
    decimals=None,
    currency="",
    numbers={
        "rounding": "halfExpand",
        "grouping": "comma",
        "negative": "minus",
        "plus": False,
        "compact": "off",
        "zero": "digits",
        "price": "tick",
        "digits": {"percent": 0, "stat": 0},
    },
)
def test_the_formatter_is_fmt(
    value: float | None,
    kind: str,
    signed: bool,
    crypto: bool,
    decimals: int | None,
    currency: str,
    numbers: dict[str, Any],
) -> None:
    s = doc(numbers)
    use_settings(s)
    try:
        expected = fmt(
            value,
            cast(Kind, kind),
            signed=signed,
            crypto=crypto,
            decimals=decimals,
            currency=currency,
        )
    finally:
        use_settings(AppSettings())
    got = ca.Formatter(s.model_dump(mode="json"))(
        value, kind, signed=signed, crypto=crypto, decimals=decimals, currency=currency
    )
    assert got == expected


def test_age_is_the_clock_minus_the_apis_time() -> None:
    f = ca.Formatter(AppSettings().model_dump(mode="json"))
    ca.NOW.insert(0, lambda: 1_800_000_000.0 + 86_400 + 185)
    try:
        assert ca.age(f, 1_800_000_000) == "as of 2027-01-15 08:00 UTC, 1,443 min old"
        assert ca.age(f, 1_800_000_000, stale=True).endswith(", stale")
        assert ca.age(f, "2026-11-20") == "the close of 2026-11-20"
        assert ca.age(f, None) == "time unknown"
    finally:
        ca.NOW.pop(0)
    assert ca.age_s(f, 86_460) == "1,441 min old"


def test_a_typed_bar_time() -> None:
    assert ca.bar_time("1795207500") == 1795207500
    assert ca.bar_time("2026-11-20") == 1795132800  # UTC midnight, as the chart's daily bars
    with pytest.raises(ca.RefusedError):
        ca.bar_time("yesterday")


def test_a_bad_body_is_one_line(capsys: pytest.CaptureFixture[str]) -> None:
    assert load("chartlab-planner").main(["market", "--body", '{"end": 2020-01-01}']) == 1
    assert capsys.readouterr().out.startswith("--body is neither JSON nor a readable JSON file")
    assert load("chartlab-alerts").main(["add", "--body", "no-such-file.json"]) == 1
    assert capsys.readouterr().out.startswith("--body is neither JSON nor a readable JSON file")


@pytest.mark.parametrize(
    "error", [TimeoutError("read"), ca.URLError(TimeoutError("connect"))], ids=["read", "connect"]
)
def test_a_slow_app_is_not_a_closed_one(
    error: Exception, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def slow(*_: object, **__: object) -> Any:
        raise error

    monkeypatch.setattr(ca._OPENER, "open", slow)  # pyright: ignore[reportPrivateUsage]
    assert load("chartlab-risk").main(["AAPL"]) == 1
    assert capsys.readouterr().out == ca.TIMED_OUT + "\n"


def test_an_answer_that_is_not_json_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class Page:
        status = 200

        def __enter__(self) -> Page:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def read(self) -> bytes:
            return b"<html>another app</html>"

    def page(*_: object, **__: object) -> Page:
        return Page()

    monkeypatch.setattr(ca._OPENER, "open", page)  # pyright: ignore[reportPrivateUsage]
    assert load("chartlab-risk").main(["AAPL"]) == 1
    assert "is not ChartLab's (not JSON)" in capsys.readouterr().out


def test_a_flag_is_written_as_a_count() -> None:
    f = ca.Formatter(AppSettings().model_dump(mode="json"))
    why = load("chartlab-why")
    assert why.by_kind(f, 1.0, "flag", None) == "1"  # "Fired here": 0 or 1
    assert why.by_kind(f, 2.5, "none", None) == "2.50"
    assert why.by_kind(f, 3.0, "money", None) == "$3.00"


def test_the_orb_scans_the_universe_when_settings_say_so(
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = AppSettings().model_dump(mode="json")
    settings["day_trading"]["scan"]["universe"] = True
    sent: list[tuple[str, str, Any]] = []
    answer: dict[str, Any] = {
        "as_of": 0,
        "session_open": 0,
        "window_end": 0,
        "rows": [],
        "left_out": [],
        "candidates": 0,
        "no_data": 0,
        "survivorship": "Today's listed symbols only.",
    }

    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        sent.append((method, url.removeprefix(ca.BASE), body))
        if url.endswith("/settings"):
            return 200, {"settings": settings}
        return 200, [] if url.endswith("/symbols") else answer

    ca.SEND.insert(0, send)
    try:
        assert load("chartlab-orb").main([]) == 0
    finally:
        ca.SEND.pop(0)
    assert "ORB scan of the universe" in capsys.readouterr().out
    assert [u for _, u, _ in sent] == ["/settings", "/scan/orb", "/symbols"]  # no watchlist read
    assert sent[1][2]["scan"]["universe"] is True


def test_a_validation_refusal_names_each_field(capsys: pytest.CaptureFixture[str]) -> None:
    """F10: the problem's ``errors`` (``app.errors._handle_validation``) on the one line."""
    problem = {
        "title": "Unprocessable Content",
        "detail": "Request validation failed",
        "errors": [
            {"loc": ["body", "assets"], "msg": "List should have at least 1 item", "type": "x"},
            {"loc": ["body", "deposits", 0, "amount"], "msg": "Field required", "type": "y"},
        ],
    }

    def refuse(*_: object) -> tuple[int, Any]:
        return 422, problem

    ca.SEND.insert(0, refuse)
    try:
        assert load("chartlab-planner").main(["market", "--body", '{"assets": []}']) == 1
    finally:
        ca.SEND.pop(0)
    assert capsys.readouterr().out == (
        "ChartLab refused it: Unprocessable Content: Request validation failed (body.assets: "
        "List should have at least 1 item; body.deposits.0.amount: Field required)\n"
    )


def test_a_pending_quote_with_values_shows_its_age(capsys: pytest.CaptureFixture[str]) -> None:
    """F8: ``pending`` with served values is a refresh: the price keeps its age; with none, its
    download is awaited."""
    settings = AppSettings().model_dump(mode="json")
    quote: dict[str, Any] = {
        "change": 1.5,
        "change_pct": 1.2,
        "stale": False,
        "error": None,
        "pending": True,
        "spark": [],
        "day_low": None,
        "day_high": None,
        "low_52w": None,
        "high_52w": None,
    }
    answers: dict[str, Any] = {
        "/settings": {"settings": settings},
        "/symbols": [],
        "/watchlists": {"watchlists": [{"name": "W", "sections": [{"symbols": ["AAA", "BBB"]}]}]},
        "/quotes": [
            {**quote, "symbol": "AAA", "time": "2026-11-19", "last": 125.5},
            {
                **quote,
                "symbol": "BBB",
                "time": None,
                "last": None,
                "change": None,
                "change_pct": None,
            },
        ],
        "/news": {"bars": []},
        "/halts": {"halts": [], "state": "off", "detail": None},
    }

    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        return 200, answers[url.removeprefix(ca.BASE).split("?")[0]]

    ca.SEND.insert(0, send)
    try:
        assert load("chartlab-brief").main(["--no-regime"]) == 0
    finally:
        ca.SEND.pop(0)
    out = capsys.readouterr().out
    assert "| AAA | 125.50 | +1.50 | +1.20% | the close of 2026-11-19, refreshing |" in out
    assert "| BBB | — | — | — | waiting for its download |" in out
