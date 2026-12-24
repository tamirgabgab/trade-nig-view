"""The tax of your shekel securities before and after RM3's CPI rule (ADR 0225).

Run on the user's machine, from ``backend/``, ChartLab running or not::

    uv run python ../scripts/cpi_rule.py

Until RM3 a shekel sale's cost was indexed by a CPI worked out inside the month (as the Planner's
is). Form 1325's rule is the last CPI published before each day. For every year with a sale of a
shekel security in a taxed account, this prints the year's gains less its losses by each, and the
most the year's tax can move by: the difference at 25%, before any set-off of losses. A dollar
security has the dollar as its index, so it is not here.

It reads the ledger and the macro cache on this computer: no network, and nothing is written in
the app. The report is saved to ``data/cpi-rule.txt``, which is not in git: it holds your amounts.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np

from app.api.ledger_allocation import account_terms
from app.api.ledger_performance import engine_accounts
from app.config import Settings
from app.display import fmt
from app.ledger import book, tax
from app.macro.service import MacroCache
from app.planner.capital_gains import taxable
from app.planner.deposits import day_number
from app.planner.inflation import historical_cpi
from app.storage.ledger import LedgerStore

OUT = Path(__file__).resolve().parents[1] / "data" / "cpi-rule.txt"
RATE = 0.25


def report(data: Path) -> list[str]:
    cached = MacroCache(data / "bars.db").read("cpi")
    if cached is None:
        return ["No CPI on this computer yet: open Portfolio > Income & tax once, then run again."]
    store = LedgerStore(data / "app.db")
    rows = store.accounts()
    terms, accounts = account_terms(store, rows), engine_accounts(store, rows).values()
    taxed = {a.id for a in accounts if not (a.model or terms[a.id].exempt)}
    mine = [t for t in store.transactions() if t.account_id in taxed]
    path, ix = historical_cpi(cached[0]), tax.Indexes(lambda _: None, cached[0])
    before: dict[int, float] = defaultdict(float)
    after: dict[int, float] = defaultdict(float)
    for p in book.run(mine, lambda _: None).sold:
        if p.currency != "ILS":
            continue
        sale, buy = path.at(np.array([day_number(p.day), day_number(p.buy_day)]))
        old = taxable(*(np.array([v]) for v in (p.proceeds, p.cost, p.cost * sale / buy)))
        before[p.day.year] += float(old[0])
        after[p.day.year] += tax.taxable_ils(p, ix) or 0.0
    if not after:
        return ["No sale of a shekel security in a taxed account: nothing changed."]

    def ils(v: float) -> str:
        return f"{fmt(v, 'money', currency='ILS'):>18}"

    lines = [f"{'Year':<6}{'Net before':>18}{'Net after':>18}{'Tax moves by at most':>22}"]
    for year in sorted(after):
        moved = abs(after[year] - before[year]) * RATE
        lines.append(f"{year:<6}{ils(before[year])}{ils(after[year])}    {ils(moved)}")
    return lines


def main() -> int:
    lines = report(Settings().chartlab_data_dir)
    print("\n".join(lines))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
