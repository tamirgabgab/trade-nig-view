"""What a fund charges a year, as ``config/fund_fees.toml`` suggests it (RM8, ADR 0238): each with
the page it is from, gathered on the file's day or its own. A suggestion only: the real portfolio's
costs mark it so until the user confirms or corrects it, and a fund with none has no fee that is
known."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "config" / "fund_fees.toml"


@dataclass(frozen=True, slots=True)
class FundFee:
    #: Percent a year.
    pct: float
    source: str
    as_of: date


@cache
def suggested() -> dict[str, FundFee]:
    """Each fund's, by its symbol."""
    with FILE.open("rb") as f:
        doc = tomllib.load(f)
    return {
        row["symbol"]: FundFee(row["fee_pct"], row["source"], row.get("as_of", doc["as_of"]))
        for row in doc["funds"]
    }
