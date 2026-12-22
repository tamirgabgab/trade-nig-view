"""``scripts/cpi_rule.py`` (RM3, ADR 0224): a year's net by the old CPI rule and by the new one."""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import numpy as np

from app.config import REPO_ROOT
from app.ledger.book import Txn, normalize
from app.macro.series import MacroSeries
from app.macro.service import MacroCache
from app.planner.deposits import day_number
from app.storage.ledger import LedgerStore


def _report(data: Path) -> list[str]:
    path = REPO_ROOT / "scripts" / "cpi_rule.py"
    spec = importlib.util.spec_from_file_location("cpi_rule", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.report(data)


def test_the_report_has_each_years_net_by_both_rules(tmp_path: Path) -> None:
    """Bought for 1,000 on 1 March 2025 and sold for 2,000 on 1 June. By the month's own index
    (100 on both days' months, then 110): 2,000 - 1,000 x 110/100 = 900. By the last one published
    (January's 100 and April's 105): 950. The tax moves by 25% of 50."""
    assert "No CPI" in _report(tmp_path)[0]
    months = [date(2025, m, 1) for m in range(1, 7)]
    cpi = MacroSeries(
        np.array([day_number(m) for m in months]),
        np.array([100.0, 100.0, 100.0, 105.0, 107.0, 110.0]),
    )
    MacroCache(tmp_path / "bars.db").store("cpi", cpi, fetched_at=0.0, source="boi")
    store = LedgerStore(tmp_path / "app.db")
    account = store.add_account("Mine", "ILS", "brokerage").id
    assert "nothing changed" in _report(tmp_path)[0]
    store.add(
        [
            normalize(
                Txn(0, account, months[2], "buy", "ILS", symbol="A.TA", units=1, amount=1000)
            ),
            normalize(
                Txn(0, account, months[5], "sell", "ILS", symbol="A.TA", units=1, amount=2000)
            ),
        ],
        lambda _: None,
    )
    _, row = _report(tmp_path)
    assert row.split() == ["2025", "₪900.00", "₪950.00", "₪12.50"]
