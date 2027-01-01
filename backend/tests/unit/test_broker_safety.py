"""CLAUDE.md section 10's amendment for the real portfolio (XY12, ADR 0190): the ledger is typed or
imported from a file. No code reaches a broker or a bank's trading service, no broker library is
a dependency or an import, the ledger's API takes no credential, and no Claude tool (the chat's
catalogue and proposals, the MCP server, the skills) reads the ledger. Alpaca's market data stays
as ADR 0040 allows it (``test_alpaca_safety.py``)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.assistant import chat, proposals
from app.config import REPO_ROOT
from app.tools import catalog, mcp_server
from tests.unit.test_alpaca_safety import SCANNED, SUFFIXES

#: Brokers' and trading venues' hosts, and Israeli banks' and brokers' sites: none is ever named.
BROKER_HOST = re.compile(
    r"(?<![a-z0-9-])(?:[a-z0-9-]+\.)*(?:"
    r"interactivebrokers\.[a-z.]+|ibkr\.com|ibllc\.com|schwab(?:api)?\.com|tdameritrade\.com|"
    r"etrade\.com|robinhood\.com|tradestation\.com|tradier\.com|oanda\.com|fxcm\.com|"
    r"saxobank\.com|ig\.com|igmarkets\.com|degiro\.[a-z.]+|tastytrade\.com|tastyworks\.com|"
    r"webull\.com|firstrade\.com|binance\.[a-z]+|coinbase\.com|kraken\.com|bitstamp\.net|"
    r"ibi\.co\.il|meitav[a-z]*\.co\.il|psagot\.co\.il|excellence\.co\.il|leumi\.co\.il|"
    r"bankhapoalim\.co\.il|discountbank\.co\.il|mizrahi-tefahot\.co\.il|fibi\.co\.il)",
    re.IGNORECASE,
)
#: Broker and exchange-trading libraries (Python and npm).
BROKER_LIBRARY = re.compile(
    r"\b(?:ib_insync|ib_async|ibapi|ibind|schwab|tda|robin_stocks|tradestation|tradier|"
    r"oandapyV20|fxcmpy|saxo_openapi|degiro_connector|ccxt|pyetrade|webull|tastytrade|"
    r"alpaca_trade_api)\b"
)
BROKER_IMPORT = re.compile(
    r"^\s*(?:from|import)\s+(?:" + BROKER_LIBRARY.pattern[2:-2] + r")\b", re.MULTILINE
)
BROKER_DEPENDENCY = re.compile(
    r"""["'](?:ib-insync|ib-async|ibapi|ibind|schwab-py|tda-api|robin-stocks|oandapyV20|"""
    r"""fxcmpy|saxo-openapi|degiro-connector|ccxt|pyetrade|webull|tastytrade|@stoqey/ib|ib|"""
    r"""@alpacahq/[a-z-]+)["'\s=<>~^@]""",
    re.IGNORECASE,
)
DEPENDENCY_FILES = frozenset({"pyproject.toml", "package.json"})
SECRET_FIELD = re.compile(r"key|token|secret|password|credential|login|user", re.IGNORECASE)


def broker_violations(text: str, *, dependencies: bool = False) -> list[str]:
    """What in ``text`` reaches a broker (empty when nothing does)."""
    found = [f"broker host {m.group(0)}" for m in BROKER_HOST.finditer(text)]
    found += [f"broker import: {m.group(0).strip()}" for m in BROKER_IMPORT.finditer(text)]
    if dependencies:
        found += [f"broker dependency {m.group(0)}" for m in BROKER_DEPENDENCY.finditer(text)]
    return found


def _files() -> list[Path]:
    this = Path(__file__).resolve()
    files: list[Path] = []
    for root in SCANNED:
        path = REPO_ROOT / root
        candidates = [path] if path.is_file() else path.rglob("*")
        files += [
            f
            for f in candidates
            if f.is_file()
            and (f.suffix in SUFFIXES or f.suffix == ".md")
            and f.resolve() != this
            and "node_modules" not in f.parts
            and "__pycache__" not in f.parts
            and "fixtures" not in f.parts  # recorded market data, not code
        ]
    return files


def test_no_code_names_a_broker_host_import_or_dependency() -> None:
    files = _files()
    assert {"pyproject.toml", "package.json", "ledger.py"} <= {f.name for f in files}
    bad = {
        str(f.relative_to(REPO_ROOT)): found
        for f in files
        if (
            found := broker_violations(
                f.read_text(encoding="utf-8", errors="replace"),
                dependencies=f.name in DEPENDENCY_FILES,
            )
        )
    }
    assert bad == {}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://api.ibkr.com/v1/api/iserver/account", "broker host api.ibkr.com"),
        ("https://localhost:5000/v1/api/portfolio interactivebrokers.com", "broker host"),
        ("POST https://api.schwabapi.com/trader/v1/accounts", "broker host api.schwabapi.com"),
        ("https://api.binance.com/api/v3/order", "broker host api.binance.com"),
        ("https://www.leumi.co.il/trade", "broker host www.leumi.co.il"),
        ("https://www.meitavtrade.co.il", "broker host www.meitavtrade.co.il"),
        ("https://api-fxpractice.oanda.com/v3/accounts", "broker host api-fxpractice.oanda.com"),
        ("from ib_insync import IB", "broker import"),
        ("import ccxt", "broker import"),
        ("    from schwab.auth import easy_client", "broker import"),
        ("import robin_stocks.robinhood as r", "broker import"),
    ],
)
def test_the_scan_catches_each_kind_of_broker_reach(text: str, expected: str) -> None:
    assert any(v.startswith(expected) for v in broker_violations(text))


@pytest.mark.parametrize(
    "text",
    [
        'dependencies = ["ib-insync>=0.9"]',
        '"ccxt": "^4.0.0"',
        '"@stoqey/ib": "1.3.0"',
        '"@alpacahq/typescript-sdk": "1.0.0"',
    ],
)
def test_the_scan_catches_a_broker_dependency(text: str) -> None:
    assert any(
        v.startswith("broker dependency") for v in broker_violations(text, dependencies=True)
    )


@pytest.mark.parametrize(
    "text",
    [
        "https://query2.finance.yahoo.com/v1/finance/search",
        "https://edge.boi.gov.il/FusionEdgeServer/sdmx/v2/data",
        "https://data.alpaca.markets/v2/stocks/bars",
        "config.json, big.com, the account's currency",
        "from app.ledger.book import run",
        '"vitest": "4.0.0"',
    ],
)
def test_market_data_and_the_ledger_pass_the_scan(text: str) -> None:
    assert broker_violations(text, dependencies=True) == []


def test_the_ledgers_api_takes_no_credential(client: TestClient) -> None:
    spec = cast("FastAPI", client.app).openapi()
    paths = {p: v for p, v in spec["paths"].items() if p.startswith("/api/ledger")}
    assert len(paths) >= 8
    names: set[str] = set()
    for item in paths.values():
        for op in item.values():
            names |= {p["name"] for p in op.get("parameters", [])}
    schemas = spec["components"]["schemas"]
    inputs = (
        "LedgerAccountIn",
        "LedgerTransactionIn",
        "LedgerImportIn",
        "ColumnMapping",
        "LedgerTermsIn",  # XY14 and XY15
        "LedgerTargetsIn",
        "LedgerPlanIn",
        "LedgerCarriedLossIn",
        "LedgerSaleIn",  # RM1
        "LedgerThesisIn",  # RM9
        "LedgerRuleIn",
        "LedgerCheckIn",
        "LedgerAnswerIn",
        "LedgerTradeIn",
        "LedgerAwardIn",  # RM10
        "LedgerGoalIn",
        "LedgerAssetIn",  # DH4
        "LedgerLoanIn",
        "LedgerMortgageIn",
        "LedgerNetWorthIn",
    )
    for name in inputs:
        names |= set(schemas[name]["properties"])
    assert not [n for n in names if SECRET_FIELD.search(n)]


def test_no_claude_tool_reads_the_ledger_while_the_switch_is_off() -> None:
    """The real portfolio is behind XY16's switch (off at first): no tool of the chat or the MCP
    server, no proposal and no skill names a ledger endpoint while it is off; only the catalogue
    names one, in its portfolio tools; and no Claude code imports a ledger module."""
    assert not [e for e in catalog.ALLOWED if "ledger" in e]
    tools = {t["name"]: str(t) for t in chat.tool_params()}
    assert not [n for n, t in tools.items() if "ledger" in t.lower()]
    assert not [t.name for t in mcp_server.tools() if t.name in catalog.PORTFOLIO]
    assert "ledger" not in " ".join(proposals.TOOLS).lower()
    sources = [
        *(REPO_ROOT / "backend" / "app" / "assistant").glob("*.py"),
        *(REPO_ROOT / "backend" / "app" / "tools").glob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.py"),
    ]
    imports = re.compile(r"app\.ledger|app\.storage\.ledger|app\.api\.ledger|ledger_api")
    assert [str(f) for f in sources if imports.search(f.read_text(encoding="utf-8"))] == []
    endpoint = re.compile(r"/ledger\b")
    named = [f.name for f in sources if endpoint.search(f.read_text(encoding="utf-8"))]
    assert named == ["catalog.py"]
    assert len(sources) > 10


def test_no_claude_tool_reads_the_notification_centre_or_today() -> None:
    """RM4's messages name a holding, and Today shows them: no tool of the chat, the MCP server or
    the catalogue (with the switch off or on), no proposal and no skill names either endpoint."""
    named = re.compile(r"/inbox\b|/today\b|app\.storage\.inbox|app\.api\.today")
    endpoints = {*catalog.ALLOWED, *(t.endpoint for t in catalog.PORTFOLIO.values())}
    assert not [e for e in endpoints if named.search(e)]
    sources = [
        *(REPO_ROOT / "backend" / "app" / "assistant").glob("*.py"),
        *(REPO_ROOT / "backend" / "app" / "tools").glob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.md"),
    ]
    assert [f.name for f in sources if named.search(f.read_text(encoding="utf-8"))] == []
    assert len(sources) > 10


def test_no_claude_tool_reads_the_tax_page() -> None:
    """TX2's page of a tax year and TX3's sale put off are the ledger's: no portfolio tool reads
    them either, with XY16's switch on. The year-end list's tool is as it was."""
    named = re.compile(r"tax-year|tax_year|ledger/wait|ledger_wait")
    assert not [t.endpoint for t in catalog.PORTFOLIO.values() if named.search(t.endpoint)]
    sources = [
        *(REPO_ROOT / "backend" / "app" / "assistant").glob("*.py"),
        *(REPO_ROOT / "backend" / "app" / "tools").glob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.md"),
    ]
    read = re.compile(r"ledger/(tax-year|wait)")
    assert [f.name for f in sources if read.search(f.read_text(encoding="utf-8"))] == []
    assert len(sources) > 10


def test_no_claude_tool_reads_the_marks_or_runs_the_demo_day() -> None:
    """DC1's notes may say anything, and the demo day reads the ledger: no tool of the chat, the MCP
    server or the catalogue, no proposal and no skill names either endpoint."""
    named = re.compile(r"/marks\b|/demo/|app\.storage\.marks|app\.demo|app\.api\.demo")
    endpoints = {*catalog.ALLOWED, *(t.endpoint for t in catalog.PORTFOLIO.values())}
    assert not [e for e in endpoints if named.search(e)]
    sources = [
        *(REPO_ROOT / "backend" / "app" / "assistant").glob("*.py"),
        *(REPO_ROOT / "backend" / "app" / "tools").glob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.md"),
    ]
    assert [f.name for f in sources if named.search(f.read_text(encoding="utf-8"))] == []
    assert len(sources) > 10


def test_no_claude_tool_reads_a_tracked_plan() -> None:
    """TY10's tracked plans (a plan against the user's actual balances) are personal: no tool of
    the chat, the MCP server or the catalogue (with the switch off or on), no proposal and no skill
    names their endpoint or imports their module."""
    named = re.compile(r"tracked|app\.planner\.tracking")
    endpoints = {*catalog.ALLOWED, *(t.endpoint for t in catalog.PORTFOLIO.values())}
    assert not [e for e in endpoints if named.search(e)]
    tools = [str(t) for t in (*chat.tool_params(), *chat.tool_params(True))]
    assert not [t for t in tools if named.search(t)]
    assert not [t.name for t in mcp_server.tools() if named.search(str(t))]
    assert not named.search(" ".join(proposals.TOOLS))
    sources = [
        *(REPO_ROOT / "backend" / "app" / "assistant").glob("*.py"),
        *(REPO_ROOT / "backend" / "app" / "tools").glob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.py"),
        *(REPO_ROOT / ".claude" / "skills").rglob("*.md"),
    ]
    assert [f.name for f in sources if named.search(f.read_text(encoding="utf-8"))] == []
    assert len(sources) > 10


def test_with_the_switch_on_the_portfolio_tools_only_read() -> None:
    """On, the portfolio's tools join; each is a ledger GET, or the plan, the sale tried out or
    the year-end list, which are computed and returned (nothing written), and none reaches an
    account or an order."""
    computed = {"POST /ledger/plan", "POST /ledger/sale", "POST /ledger/year-end"}
    on = catalog.listed(True)
    assert set(on) - set(catalog.TOOLS) == set(catalog.PORTFOLIO)
    assert {t["name"] for t in chat.tool_params(True)} >= set(catalog.PORTFOLIO)
    for t in catalog.PORTFOLIO.values():
        method, path = t.endpoint.split(" ", 1)
        assert path.startswith("/ledger/")
        assert method == "GET" or t.endpoint in computed


def test_a_portfolio_tool_with_the_switch_off_is_refused_before_any_ledger_request() -> None:
    asked: list[str] = []

    def send(method: str, url: str, body: object) -> tuple[int, object]:
        asked.append(f"{method} {url}")
        return 200, {"settings": {"privacy": {"portfolio_tools": False}}}

    with pytest.raises(catalog.InputError, match="No tool 'portfolio_holdings'"):
        catalog.call("portfolio_holdings", None, send)
    assert asked == ["GET /settings"]
