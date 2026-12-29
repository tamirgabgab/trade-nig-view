"""Write ``backend/tests/fixtures/appdb/app-v<VERSION>.db``: an ``app.db`` of the code's schema
with synthetic data in every table (AB3, ADR 0176).

Run from ``backend``: ``uv run python ../scripts/make_appdb_fixture.py``. The file is built by the
app itself on a throw-away data folder, offline, on the test universe and without ``.env``: a
watchlist, a layout, drawings, a symbol note, a watcher and a saved screen with every kind of
group (LK7), the ledger's rows (XY12) and a tracked plan (TY10)
through the API, as a user makes them, then one synthetic row in every table still empty. Nothing
personal and no key is in it.

A round that changes ``app.db``'s schema bumps ``app.storage.schema.VERSION`` with its migration
and runs this once more: the new fixture sits beside the old ones, which stay committed, so CI
opens every old schema with the new code (``tests/unit/test_appdb_fixture.py``).
"""

from __future__ import annotations

import base64
import shutil
import sqlite3
import sys
import tempfile
import zlib
from contextlib import closing
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.bars import Interval  # noqa: E402
from app.models.follow_ups import FollowUpPlan, ShadowTrade  # noqa: E402
from app.models.symbols import SymbolInfo  # noqa: E402
from app.storage.schema import VERSION  # noqa: E402

FIXTURES = BACKEND / "tests" / "fixtures"
OUT = FIXTURES / "appdb" / f"app-v{VERSION}.db"
DOCUMENT = '{"schema_version": 1, "synthetic": true}'
#: Columns that hold JSON, and the values a CHECK allows.
JSON_COLUMNS = {"document", "body", "detail", "report", "summary", "request", "value"}
CHOICES: dict[tuple[str, str], object] = {
    ("decision_journal", "kind"): "note",
    ("journal_tags", "grp"): "setup",
}
#: Columns the app parses as it starts: a valid value, or it does not start.
TRADE = ShadowTrade(
    id="synthetic",
    alert_id="synthetic",
    title="Synthetic",
    symbol="AAA",
    kind="price",
    interval=Interval.D1,
    plan=FollowUpPlan(),
    side="long",
    benchmark="^IDX",
    fired_at=1767571200.0,
    seq=1,
    state="closed",  # closed: the start has nothing left to play
    closed_at=1767571200.0,
)
CHOICES[("follow_ups", "body")] = TRADE.model_dump_json()
#: An added Tel Aviv security (XY11b), as the app stores one it checked.
CHOICES[("added_symbols", "name")] = "SYN.TA"
CHOICES[("added_symbols", "document")] = (
    '{"schema_version": 1, '
    + SymbolInfo(
        symbol="SYN.TA",
        display="SYN.TA",
        name="Synthetic",
        type="stock",
        group="Added",
        exchange="TASE",
        currency="ILS",
        timezone="Asia/Jerusalem",
    ).model_dump_json()[1:]
)
CHOICES[("follow_ups", "state")] = TRADE.state
CHOICES[("follow_ups", "closed_at")] = TRADE.closed_at
#: A conversation the chat can open (XY8): not deleted, its two lists zlib-compressed JSON.
CHOICES[("chat_conversations", "deleted")] = None
CHOICES[("chat_conversations", "api")] = zlib.compress(b"[]")
CHOICES[("chat_conversations", "display")] = zlib.compress(b"[]")
#: A message the notification centre lists (UT4): a kind it knows, a link it parses.
CHOICES[("inbox", "kind")] = "app"
CHOICES[("marks", "result")] = "passed"
CHOICES[("inbox", "body")] = "Synthetic"
CHOICES[("inbox", "link")] = '{"view": "chart"}'
#: A stand-in as the Stress tab saves it (RM5).
CHOICES[("ledger_stand_ins", "how")] = "beta"
#: What the portfolio's guard remembers (RM4).
CHOICES[("ledger_guard", "state")] = (
    '{"checked": "2026-01-05", "told": {"holding": {"AAA": "2026-01-05"}}}'
)


def settings(data: Path) -> Settings:
    threads = (
        "agent_thread",
        "backup_thread",
        "relations_thread",
        "ranking_thread",
        "research_agent_thread",
        "guard_thread",
        "notify_thread",
    )
    return Settings(
        _env_file=None,  # pyright: ignore[reportCallIssue] - pydantic-settings' own argument
        offline=True,
        chartlab_data_dir=data,
        universe_file=FIXTURES / "universe.toml",
        fixtures_dir=FIXTURES,
        chartlab_allowed_hosts=["testserver"],  # TestClient's host name
        **dict.fromkeys(threads, False),
    )


def through_the_api(client: TestClient) -> None:
    """What a user makes, as the app stores it."""
    sections: list[dict[str, object]] = [
        {"title": "Stocks", "symbols": ["AAA", "BBB"]},
        {"title": "Index", "symbols": []},
    ]
    line = {
        "id": "d1",
        "type": "trend_line",
        "points": [{"time": 1767571200, "price": 100.0}, {"time": 1769990400, "price": 110.0}],
        "style": {"line_color": "#FF9800", "line_width": 2, "line_style": "dashed"},
    }
    chart = {"symbol": "idx", "interval": "1D", "chart_type": "candles", "scale_mode": "log"}
    for response in (
        client.put("/api/watchlists/Synthetic", json={"revision": 0, "sections": sections}),
        client.put("/api/drawings/AAA", json={"revision": 0, "drawings": [line]}),
        client.put("/api/layouts/Synthetic", json={"revision": 0, **chart}),
        client.put("/api/symbol-notes/AAA", json={"note": "Synthetic note"}),
    ):
        if not response.is_success:
            raise SystemExit(response.text)
    rules(client)
    ledger(client)
    tracked(client)


def rules(client: TestClient) -> None:
    """A watcher and a saved screen with LK7's groups (at least k, a score), a row with ``until``
    and the watcher's ``hold_bars``; and a watcher that runs a state machine (LK14)."""
    rsi = {"indicator": 0, "output": "rsi"}
    price = {"field": "price"}
    filters: dict[str, object] = {
        "indicators": [{"id": "rsi", "params": {"length": 14}}],
        "groups": [
            {
                "op": "at_least",
                "k": 1,
                "rows": [
                    {"left": rsi, "op": "lt", "right": {"value": 30}, "until": 35},
                    {"left": price, "op": "gt", "right": {"value": 50}},
                ],
            },
            {
                "op": "score",
                "threshold": 1.5,
                "rows": [
                    {"left": price, "op": "gt", "right": {"value": 60}, "weight": 2},
                    {"left": {"expr": "held(close > 1, 3)"}, "weight": -0.5},
                ],
            },
        ],
    }
    rule = {
        "kind": "watcher",
        "filters": filters,
        "hold_bars": 3,
    }
    # Paused: the app would check an active one as it starts, and store its state.
    alert = {"symbol": "AAA", "title": "Synthetic", "trigger": "rearm", "active": False} | {
        "rule": rule
    }
    machine = {
        "start": [{"when": "cross_above(close, sma(20))", "to": "Above"}],
        "states": [
            {
                "name": "Above",
                "moves": [{"when": "close > @level", "to": "Higher"}],
                "limit": 10,
                "remember": [{"name": "level", "expr": "highest(high, 5)"}],
            },
            {"name": "Higher", "limit": 5, "ring": True},
        ],
        "cancel": "close < @entry_low",
    }
    states = {"kind": "watcher", "filters": {"groups": []}, "machine": machine}
    for response in (
        client.post("/api/alerts", json=alert),
        client.post("/api/alerts", json={**alert, "trigger": "every", "rule": states}),
        client.put(
            "/api/screens/Synthetic",
            json={"revision": 0, "source": {"watchlist": "Synthetic"}, "filters": filters},
        ),
    ):
        if not response.is_success:
            raise SystemExit(response.text)


def tracked(client: TestClient) -> None:
    """TY10: a Withdraw plan saved for tracking (its fan from simulated worlds on an assumed
    return) and a balance put down, as the Track tab saves them."""
    plan = {
        "start": "2026-01-15",
        "months": 24,
        "capital": 1_000_000,
        "cost_share_pct": 50,
        "rule": {"kind": "guardrails", "rate": 5},
        "returns": {"mode": "assumed", "yearly_pct": 4},
        "market": {"assets": [{"symbol": "AAA"}], "use_fx": False},
        "inflation": {"mode": "assumed", "mean_pct": 2},
        "method": "monte_carlo",
        "market_sd_pct": 12,
        "runs": 50,
    }
    made = client.post("/api/planner/tracked/Synthetic", json={"plan": plan})
    if not made.is_success:
        raise SystemExit(made.text)
    typed = {"revision": made.json()["revision"], "balance": 990_000.0}
    put = client.put("/api/planner/tracked/Synthetic/balances/3", json=typed)
    if not put.is_success:
        raise SystemExit(put.text)


def ledger(client: TestClient) -> None:
    """XY12: an account, two typed transactions, a saved mapping and an import of one row, each
    as the ledger checks it (no row the app would refuse); XY13: a fund with a basket, a price;
    XY14 and XY15: an account's fee, a set of targets and a carried loss."""
    made = client.post(
        "/api/ledger/accounts", json={"name": "Synthetic", "currency": "ILS", "kind": "brokerage"}
    )
    if not made.is_success:
        raise SystemExit(made.text)
    account = made.json()["id"]
    mapping = {
        "columns": {
            "day": "day",
            "kind": "kind",
            "symbol": "symbol",
            "units": "units",
            "amount": "amount",
        },
        "currency": "USD",
    }
    csv = "day,kind,symbol,units,amount\n2026-01-06,buy,AAA,2,20\n"
    content = base64.b64encode(csv.encode()).decode()
    for response in (
        client.post(
            "/api/ledger/transactions",
            json={
                "account_id": account,
                "kind": "deposit",
                "currency": "USD",
                "amount": 100,
                "day": "2026-01-02",
            },
        ),
        client.post(
            "/api/ledger/transactions",
            json={
                "account_id": account,
                "kind": "buy",
                "currency": "USD",
                "symbol": "AAA",
                "units": 1,
                "amount": 10,
                "fee": 0.5,
                "day": "2026-01-05",
            },
        ),
        client.put("/api/ledger/mappings/Synthetic", json=mapping),
        client.post(
            "/api/ledger/import",
            json={
                "account_id": account,
                "file_name": "synthetic.csv",
                "content": content,
                "mapping": mapping,
            },
        ),
    ):
        if not response.is_success:
            raise SystemExit(response.text)
    row = {"account_id": account, "kind": "buy", "currency": "USD", "day": "2026-01-06"}
    changed = client.put(  # UI2: the import's row, no longer as its file gave it
        "/api/ledger/transactions/3",
        json={"transaction": row | {"symbol": "AAA", "units": 2, "amount": 21}},
    )
    if not changed.is_success:
        raise SystemExit(changed.text)
    fund = client.post(
        "/api/ledger/accounts", json={"name": "Fund", "currency": "ILS", "kind": "study_fund"}
    )
    if not fund.is_success:
        raise SystemExit(fund.text)
    basket = {
        "members": [{"symbol": "AAA", "weight": 70}],
        "cash": 30,
        "fee_balance": 0.5,
        "fee_deposit": 1,
        "hedged": 0,
    }
    for response in (  # XY13: a fund's basket and a typed price
        client.put(f"/api/ledger/baskets/{fund.json()['id']}", json=basket),
        client.put("/api/ledger/prices/SYN.TA", json={"day": "2026-01-05", "price": 12.5}),
        client.put(
            f"/api/ledger/accounts/{account}/terms",
            json={"fee_min": 5, "fee_pct": 0.1, "tax_withheld": False, "us_broker": True},
        ),
        client.put(
            "/api/ledger/targets/asset_type",
            json={"weights": {"Stocks": 90, "Cash": 10}, "active": True},
        ),
        client.put("/api/ledger/carried-loss", json={"amount": 1000, "year": 2025}),
        client.put("/api/ledger/advances/2026/1", json={"paid": 250}),  # RM3
        client.post("/api/ledger/theses/AAA", json={"why": "Synthetic", "sell_when": "Later"}),
        client.put("/api/ledger/rules/fee", json={"value": 0.5}),  # RM9
        client.put(
            "/api/ledger/answers",
            json={
                "account_id": account,
                "day": "2026-01-05",
                "symbol": "AAA",
                "side": "buy",
                "reason": "Synthetic",
            },
        ),
        client.post(  # RM10
            "/api/ledger/awards",
            json=[{"kind": "rsu", "symbol": "AAA", "day": "2024-05-15", "units": 160}],
        ),
        client.post(
            "/api/ledger/goals",
            json={"name": "Synthetic", "day": "2040-01-01", "amount": 1000, "accounts": [1]},
        ),
        client.post(  # DH4
            "/api/ledger/assets",
            json={
                "name": "Synthetic car",
                "kind": "vehicle",
                "pace_pct": -12,
                "values": [{"day": "2026-01-05", "amount": 80000}],
            },
        ),
        client.post(
            "/api/ledger/loans",
            json={
                "name": "Synthetic loan",
                "day": "2026-01-05",
                "amount": 100000,
                "months": 60,
                "rate_pct": 6,
                "balances": [{"day": "2026-06-10", "amount": 92000}],
            },
        ),
        client.put(
            "/api/ledger/mortgage",
            json={
                "apartment": "Synthetic",
                "day": "2026-01-05",
                "amount": 610000,
                "balances": [{"day": "2026-06-10", "amount": 600000}],
            },
        ),
    ):
        if not response.is_success:
            raise SystemExit(response.text)


def value(table: str, name: str, kind: str) -> object:
    if (table, name) in CHOICES:
        return CHOICES[table, name]
    if kind == "TEXT":
        return DOCUMENT if name in JSON_COLUMNS else "synthetic"
    if kind == "BLOB":
        return b"{}"
    return 1.0 if kind == "REAL" else 1


def fill_the_rest(path: Path) -> None:
    """One synthetic row in every table still empty."""
    with closing(sqlite3.connect(path)) as conn, conn:
        tables = [
            str(t)
            for (t,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        for table in tables:
            if conn.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]:  # noqa: S608
                continue
            columns = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
            keys = [c for c in columns if c[5]]
            names: list[str] = []
            values: list[object] = []
            for _, name, kind, _, _, pk in columns:
                if pk and len(keys) == 1 and kind == "INTEGER":
                    continue  # its rowid
                names.append(f'"{name}"')
                values.append(value(table, name, kind))
            marks = ", ".join("?" * len(values))
            conn.execute(
                f'INSERT INTO "{table}" ({", ".join(names)}) VALUES ({marks})',  # noqa: S608
                values,
            )


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp) / "data"
        with TestClient(create_app(settings(data))) as client:
            through_the_api(client)
        path = data / "app.db"
        fill_the_rest(path)
        with closing(sqlite3.connect(path)) as conn:
            conn.execute("PRAGMA journal_mode=DELETE")  # one file, no -wal beside it
            conn.execute("VACUUM")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, OUT)
    print(f"Wrote {OUT} (schema version {VERSION})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
