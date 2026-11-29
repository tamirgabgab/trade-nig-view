"""The rule-learning report on a synthetic recordings folder of the recorder's shape (A2a)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.data.seconds import NS, Rule, Trades, bars_from_trades
from app.data.trade_rules import main

DAY = "2026-11-24"
T0 = int(np.datetime64(f"{DAY}T00:00:00", "s").astype(np.int64))
TRUTH: dict[tuple[str, str], Rule] = {
    ("B", " "): (True, True),
    ("B", "F"): (True, True),
    ("B", "I"): (False, True),  # odd lot
    ("B", "W"): (False, True),  # average price
    ("B", "O"): (True, True),  # opening print
    ("B", "Q"): (False, False),  # official open: neither
}
# UTC minutes of each window (EST: the session is 14:30-21:00 UTC); 'hour' is only checked.
WINDOWS = {
    "open": [14 * 60 + 30 + i for i in range(3)],
    "mid": [17 * 60 + i for i in range(3)],
    "close": [20 * 60 + 58 + i for i in range(3)],  # the last one is 16:00 New York: extended
    "hour": [15 * 60 + i for i in range(10)],
}


def _rows(official_open: bool) -> dict[str, list[dict[str, Any]]]:
    rng = np.random.default_rng(7)
    price = 600.0
    out: dict[str, list[dict[str, Any]]] = {}
    for label, minutes in WINDOWS.items():
        rows: list[dict[str, Any]] = []
        for minute in minutes:
            start = (T0 + minute * 60) * NS
            for k in range(60):
                price += float(rng.choice([-0.01, 0.0, 0.01]))
                codes = [[" "], [" "], [" ", "I"], ["F"], ["W"]][int(rng.integers(0, 5))]
                off = -2.0 if "I" in codes else 3.0 if "W" in codes else 0.0
                rows.append(_row(start + k * 990_000_000, price + off, rng.integers(1, 400), codes))
            if label == "open" and minute == minutes[0]:
                # The opening print, and on demand the official open of the same size and price.
                rows.append(_row(start + 400_000_000, price, 5000, ["O"]))
                if official_open:
                    rows.append(_row(start + 400_000_001, price, 5000, ["Q"]))
        rows.sort(key=lambda r: r["t"])
        out[label] = rows
    return out


def _row(ns: int, price: float, size: object, codes: list[str]) -> dict[str, Any]:
    return {"t": f"{np.datetime64(ns, 'ns')}Z", "p": round(price, 2), "s": int(str(size)),
            "z": "B", "c": codes, "i": 1, "x": "P"}  # fmt: skip


def _record(folder: Path, official_open: bool) -> None:
    every: list[dict[str, Any]] = []
    for label, rows in _rows(official_open).items():
        half = len(rows) // 2  # two pages: the report joins them
        for n, page in enumerate((rows[:half], rows[half:]), start=1):
            path = folder / f"trades_SPY_{DAY}_{label}_p{n}.json"
            path.write_text(json.dumps({"trades": page, "next_page_token": None}), "utf-8")
        every += rows
    every.sort(key=lambda r: r["t"])
    ref = bars_from_trades([Trades.from_rows(every)], 60, TRUTH)  # stands for Alpaca's 1m bars
    bars = [
        {"t": f"{np.datetime64(int(t), 's')}Z", "o": o, "h": h, "l": lo, "c": c, "v": v}
        for t, o, h, lo, c, v in zip(
            ref.time, ref.open, ref.high, ref.low, ref.close, ref.volume, strict=True
        )
    ]
    (folder / f"bars_SPY_1Min_{DAY}.json").write_text(json.dumps({"bars": bars}), "utf-8")
    names = {"O": "Opening Prints", "Q": "Market Center Official Open"}
    (folder / "meta_conditions_trade_B.json").write_text(json.dumps(names), "utf-8")


def test_the_report_passes_when_the_rules_rebuild_every_checked_minute(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, official_open=False)
    assert main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Opening Prints" in out
    assert "aliases (two flags the data cannot tell apart):\n  none" in out
    assert "checked regular-hours minutes matching on all five fields: 10 of 10" in out
    assert out.rstrip().splitlines()[-2].endswith("PASS")
    assert "'BW': (False, True)" in out  # the off-market average-price trades never set it


def test_an_official_open_twin_of_the_opening_print_is_an_alias_and_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, official_open=True)
    assert main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "volume: B'O' and B'Q' (together in regular hours)" in out
    assert out.rstrip().splitlines()[-2].endswith("FAIL")


def test_an_empty_folder_says_what_to_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([str(tmp_path)]) == 1
    assert "record-alpaca.ps1" in capsys.readouterr().out
