"""The leaderboard's out-of-sample excess returns, kept for its family tests (QB3, ADR 0146).

Each row's (a family and a side) out-of-sample equity on each symbol, and buy-and-hold's over
the same bars, are read at each day's last bar (a session's, for intraday bars, ``bar_days``);
the row's daily excess return over buy-and-hold is kept in a ``.npz`` file of the profile's
folder (no pickles), so a run that stopped and resumed still tests every row at its end. On each
symbol the rows that ran there are one family, on the days they share. A daily return of a run
on daily bars is its bar's return, so nothing changes there; intraday bars become days, so a
Day run's family is tens of times smaller than its bars (as AG5's record is).
"""

from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass
from functools import reduce
from pathlib import Path

import numpy as np

from app.backtest.metrics import bar_returns
from app.models.bars import FloatArray, IntArray

TRADING_DAYS = 252.0


@dataclass(frozen=True, slots=True)
class Series:
    """One row's daily excess over buy-and-hold on one symbol."""

    days: IntArray  # day numbers, ascending
    excess: FloatArray
    per_year: float  # its days in a year (252 for intraday bars, the bars' own otherwise)


def daily_excess(
    days: IntArray, equity: FloatArray, held: FloatArray, capital: float, per_year: float
) -> Series:
    """``equity`` and ``held`` (one value a bar, from the capital) read at each day's last bar
    of ``days``; the strategy's daily return minus buy-and-hold's."""
    last = np.flatnonzero(np.append(days[1:] != days[:-1], True))
    excess = bar_returns(equity[last], capital) - bar_returns(held[last], capital)
    year = TRADING_DAYS if len(last) < len(days) else per_year
    return Series(days[last].astype(np.int64), excess, year)


class FamilyReturns:
    """A folder of ``<profile>/<row hash>.npz`` files, one a leaderboard row."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _file(self, profile: str, row: str) -> Path:
        name = hashlib.sha1(row.encode()).hexdigest()  # noqa: S324 - a file name
        return self.root / profile / f"{name}.npz"

    def clear(self, profile: str) -> None:
        shutil.rmtree(self.root / profile, ignore_errors=True)

    def save(self, profile: str, row: str, series: dict[str, Series]) -> None:
        path = self._file(profile, row)
        path.parent.mkdir(parents=True, exist_ok=True)
        arrays: dict[str, np.ndarray] = {"row": np.array(row)}
        for k, (symbol, s) in enumerate(series.items()):
            arrays[f"s{k}"] = np.array(symbol)
            arrays[f"d{k}"], arrays[f"x{k}"] = s.days, s.excess
            arrays[f"y{k}"] = np.array(s.per_year)
        np.savez(path, allow_pickle=False, **arrays)

    def load(self, profile: str, row: str) -> dict[str, Series] | None:
        """The row's series; None when it was not kept (a run from before QB3)."""
        path = self._file(profile, row)
        if not path.exists():
            return None
        with np.load(path, allow_pickle=False) as f:
            count = sum(1 for k in f.files if k.startswith("s"))
            return {
                str(f[f"s{k}"]): Series(f[f"d{k}"], f[f"x{k}"], float(f[f"y{k}"]))
                for k in range(count)
            }


def on_symbol(rows: dict[str, Series]) -> tuple[list[str], FloatArray, float]:
    """The rows that ran on a symbol as one family: their names, their excess on the days they
    all have (one column a row) and the days a year."""
    names = list(rows)
    shared = reduce(np.intersect1d, (rows[n].days for n in names))
    columns = [rows[n].excess[np.isin(rows[n].days, shared)] for n in names]
    per_year = rows[names[0]].per_year
    return names, np.column_stack(columns) if columns else np.empty((0, 0)), per_year
