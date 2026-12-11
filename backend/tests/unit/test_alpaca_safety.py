"""CLAUDE.md section 10 (ADR 0040): ChartLab may use Alpaca's market-data API only.

The code and the scripts may name no Alpaca host other than the two data hosts, never import
Alpaca's SDK (it carries the trading and broker clients) and never name a trading or account
endpoint, and a websocket goes to the stream host only. The docs are not scanned: they describe
the trading hosts on purpose. The Claude skills (DT15, ADR 0136) are, their ``SKILL.md`` included.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.config import REPO_ROOT

DATA_HOSTS = frozenset({"data.alpaca.markets", "stream.data.alpaca.markets"})
SCANNED = (
    "backend/app",
    "backend/tests",
    "backend/pyproject.toml",
    "scripts",
    "strategies",
    "frontend/src",
    "frontend/e2e",
    "frontend/package.json",
    "frontend/vite.config.ts",
    "frontend/playwright.config.ts",
    "frontend/eslint.config.js",
    ".github",
    ".claude/skills",
)
SUFFIXES = frozenset(
    {".py", ".ps1", ".sh", ".ts", ".tsx", ".js", ".mjs", ".toml", ".json", ".yml", ".yaml"}
)
HOST = re.compile(r"[a-z0-9.-]*alpaca\.markets", re.IGNORECASE)
WEBSOCKET = re.compile(r"wss?://([a-z0-9.-]+)", re.IGNORECASE)  # the keys go in a frame's body
SDK_IMPORT = re.compile(r"^\s*(?:from|import)\s+alpaca\b", re.MULTILINE)
SDK_DEPENDENCY = re.compile(r"alpaca-py|alpaca-trade-api", re.IGNORECASE)
TRADING_PATHS = re.compile(r"/v2/(?:orders|account|positions|watchlists|assets)\b")


def violations(text: str) -> list[str]:
    """What in ``text`` breaks the data-only rule (empty when nothing does)."""
    found = [f"host {h}" for h in HOST.findall(text) if h.lower() not in DATA_HOSTS]
    found += [
        f"websocket host {h}"
        for h in WEBSOCKET.findall(text)
        if h.lower() != "stream.data.alpaca.markets"
    ]
    found += [f"SDK import: {m.group(0).strip()}" for m in SDK_IMPORT.finditer(text)]
    found += [f"SDK dependency: {m.group(0)}" for m in SDK_DEPENDENCY.finditer(text)]
    found += [f"trading endpoint {m.group(0)}" for m in TRADING_PATHS.finditer(text)]
    return found


def _scanned_files() -> list[Path]:
    this = Path(__file__).resolve()
    files: list[Path] = []
    for root in SCANNED:
        path = REPO_ROOT / root
        candidates = [path] if path.is_file() else path.rglob("*")
        files += [
            f
            for f in candidates
            if f.is_file()
            and (f.suffix in SUFFIXES or (f.suffix == ".md" and root == ".claude/skills"))
            and f.resolve() != this
            and "node_modules" not in f.parts
            and "__pycache__" not in f.parts
        ]
    return files


def test_code_and_scripts_reach_alpaca_market_data_only() -> None:
    files = _scanned_files()
    names = {f.name for f in files}
    # The scan reaches the scripts, the strategies the backend runs and the e2e servers.
    assert {"alpaca-probe.ps1", "serve-backend.mjs", "vite.config.ts", "eslint.config.js"} <= names
    assert {"chartlab_api.py", "SKILL.md"} <= names  # the skills' scripts and their instructions
    assert all((REPO_ROOT / root).exists() for root in SCANNED)  # no root renamed away
    bad = {
        str(f.relative_to(REPO_ROOT)): found
        for f in files
        if (found := violations(f.read_text(encoding="utf-8", errors="replace")))
    }
    assert bad == {}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://paper-api.alpaca.markets/v2", "host paper-api.alpaca.markets"),
        ("https://api.alpaca.markets", "host api.alpaca.markets"),
        ("from alpaca.trading.client import TradingClient", "SDK import"),
        ("import alpaca", "SDK import"),
        ('dependencies = ["alpaca-py>=0.45"]', "SDK dependency"),
        ("client.post('/v2/orders', json=order)", "trading endpoint"),
        ("GET /v2/account", "trading endpoint"),
        ("wss://example.com/feed", "websocket host example.com"),
    ],
)
def test_the_scan_catches_each_kind_of_violation(text: str, expected: str) -> None:
    assert any(v.startswith(expected) for v in violations(text))


@pytest.mark.parametrize(
    "text",
    [
        "https://data.alpaca.markets/v2/stocks/AAPL/bars",
        "wss://stream.data.alpaca.markets/v2/iex",
        "/v2/stocks/snapshots?symbols=AAPL,SPY",
        "from app.data.providers.alpaca import AlpacaProvider",
    ],
)
def test_market_data_use_passes_the_scan(text: str) -> None:
    assert violations(text) == []


def skill_violations(text: str) -> list[str]:
    """The skills talk to ChartLab on loopback only: they may name no Alpaca host at all, the data
    hosts included, with or without a scheme (DT17, the skills reader's F17)."""
    return [f"host {h}" for h in HOST.findall(text)]


def test_the_skills_name_no_alpaca_host() -> None:
    skills = REPO_ROOT / ".claude" / "skills"
    bad = {
        str(f.relative_to(REPO_ROOT)): found
        for f in skills.rglob("*")
        if f.is_file()
        and "__pycache__" not in f.parts
        and (found := skill_violations(f.read_text(encoding="utf-8", errors="replace")))
    }
    assert bad == {}


def test_a_bare_data_host_in_a_skill_is_caught() -> None:
    text = "See data.alpaca.markets/v1beta1/news"
    assert violations(text) == []  # allowed in the backend, which reads market data
    assert skill_violations(text) == ["host data.alpaca.markets"]
