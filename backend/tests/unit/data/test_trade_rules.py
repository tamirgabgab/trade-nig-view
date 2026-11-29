"""The rule-learning report on a synthetic recordings folder of the recorder's shape (A2a)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.data.seconds import NS, Rule, Trades, bars_from_trades
from app.data.trade_rules import Window, main, misses

FIT_DAY, CHECK_DAY = "2026-11-24", "2026-11-25"
TRUTH: dict[tuple[str, str], Rule] = {
    (tape, code): rule
    for tape in "AB"
    for code, rule in {
        " ": (True, True),
        "F": (True, True),
        "I": (False, True),  # odd lot
        "W": (False, True),  # average price
        "O": (True, True),  # opening print
        "Q": (False, False),  # official open: neither
        "u=canceled": (False, False),  # a cancelled trade never happened
    }.items()
}
# UTC minutes of each window (EST: the session is 14:30-21:00 UTC). The check day is never fitted.
WINDOWS = {
    (FIT_DAY, "open"): [14 * 60 + 30 + i for i in range(3)],
    (FIT_DAY, "mid"): [17 * 60 + i for i in range(3)],
    (FIT_DAY, "close"): [20 * 60 + 58 + i for i in range(3)],  # the last is 16:00 NY: extended
    (CHECK_DAY, "check"): [15 * 60 + i for i in range(10)],
}


def _row(
    tape: str, ns: int, price: float, size: int, codes: list[str], u: str | None = None
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "t": f"{np.datetime64(ns, 'ns')}Z", "p": round(price, 2), "s": size, "z": tape,
        "c": codes, "i": ns % 100_000, "x": "P",
    }  # fmt: skip
    if u:
        row["u"] = u
    return row


def _rows(tape: str, opening: list[tuple[str, int]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    rng = np.random.default_rng(7 if tape == "B" else 8)
    price = 600.0
    out: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for (day, label), minutes in WINDOWS.items():
        t0 = int(np.datetime64(f"{day}T00:00:00", "s").astype(np.int64))
        rows: list[dict[str, Any]] = []
        for n, minute in enumerate(minutes):
            start = (t0 + minute * 60) * NS
            for k in range(60):
                price += float(rng.choice([-0.01, 0.0, 0.01]))
                codes = [[" "], [" "], [" ", "I"], ["F"], ["W"]][int(rng.integers(0, 5))]
                off = -2.0 if "I" in codes else 3.0 if "W" in codes else 0.0
                rows.append(
                    _row(
                        tape, start + k * 990_000_000, price + off, int(rng.integers(1, 400)), codes
                    )
                )
            if label == "open" and n == 0:  # the opening prints, all at one price
                rows += [_row(tape, start + 400_000_000, price, s, [c]) for c, s in opening]
            if (label, n) in {("mid", 0), ("check", 1)}:  # a cancelled trade, far off the market
                rows.append(_row(tape, start + 500_000_001, price + 5, 7777, [" "], "canceled"))
            if (label, n) == ("check", 2):  # a condition the fit never met (UNSEEN: volume only)
                rows.append(_row(tape, start + 500_000_002, price, 50, ["Z"]))
        rows.sort(key=lambda r: r["t"])
        out[(day, label)] = rows
    return out


def _record(folder: Path, symbol: str, tape: str, opening: list[tuple[str, int]]) -> None:
    days: dict[str, list[dict[str, Any]]] = {}
    for (day, label), rows in _rows(tape, opening).items():
        half = len(rows) // 2  # two pages: the report joins them
        for n, page in enumerate((rows[:half], rows[half:]), start=1):
            path = folder / f"trades_{symbol}_{day}_{label}_p{n}.json"
            path.write_text(json.dumps({"trades": page, "next_page_token": None}), "utf-8")
        days.setdefault(day, []).extend(rows)
    for day, rows in days.items():
        rows.sort(key=lambda r: r["t"])
        ref = bars_from_trades([Trades.from_rows(rows)], 60, TRUTH)  # stands for Alpaca's bars
        bars = [
            {"t": f"{np.datetime64(int(t), 's')}Z", "o": o, "h": h, "l": lo, "c": c, "v": v}
            for t, o, h, lo, c, v in zip(
                ref.time, ref.open, ref.high, ref.low, ref.close, ref.volume, strict=True
            )
        ]
        (folder / f"bars_{symbol}_1Min_{day}.json").write_text(json.dumps({"bars": bars}), "utf-8")
    names = {"O": "Opening Prints", "Q": "Market Center Official Open"}
    (folder / f"meta_conditions_trade_{tape}.json").write_text(json.dumps(names), "utf-8")


def _verdict(out: str) -> str:
    return out.rstrip().splitlines()[-2]


def test_the_rules_fitted_on_one_day_rebuild_every_minute_of_another(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, "SPY", "B", [("O", 5000)])
    assert main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Opening Prints" in out
    assert "aliases (each flip alone loses fields, both together do not):\n  none" in out
    assert "trades Alpaca marks as updated (u): 2" in out
    assert "'Bu=canceled': (False, False)" in out  # learned on the fitted day, checked on the next
    assert "'BW': (False, True)" in out  # the off-market average-price trades never set it
    assert "10 of 10 (1 with a condition the fit never met)" in _verdict(out)
    assert _verdict(out).endswith("PASS")


def test_an_official_open_twin_of_the_opening_print_is_an_unresolved_alias(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, "SPY", "B", [("O", 5000), ("Q", 5000)])
    main([str(tmp_path)])
    out = capsys.readouterr().out
    assert "volume: B'O' and B'Q' (together in regular hours); unresolved" in out
    assert _verdict(out).endswith("FAIL")


def test_the_other_tape_of_the_plan_resolves_the_alias_as_an_exception(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, "SPY", "B", [("O", 5000), ("Q", 5000)])
    _record(tmp_path, "BRK.B", "A", [("O", 3000), ("Q", 1200)])  # tape A tells them apart
    main([str(tmp_path)])
    out = capsys.readouterr().out
    assert "volume: B'O' and B'Q' (together in regular hours); resolved as on tape A" in out
    assert "exceptions: B'O'/B'Q' as on tape A -> PASS" in _verdict(out)
    rules = out.rstrip().splitlines()[-1]
    assert "'AQ': (False, False)" in rules
    assert "'BQ': (False, False)" in rules
    assert "'BO': (False, True)" in rules  # the volume as on tape A; the price undecided


def test_a_volume_gap_lists_the_trades_of_exactly_that_size() -> None:
    rows = [_row("C", (1_795_446_000 + k) * NS, 100.0, 10, ["@"]) for k in range(5)] + [
        _row("C", (1_795_446_000 + 9) * NS, 100.0, 37, ["@", "I"])
    ]
    trades = Trades.from_rows(rows)
    truth: dict[tuple[str, str], Rule] = {("C", "@"): (True, True), ("C", "I"): (False, False)}
    ref = bars_from_trades([trades], 60, truth)
    bar = {"o": ref.open[0], "h": ref.high[0], "l": ref.low[0], "c": ref.close[0], "v": 50.0}
    window = Window("AAPL_2026-11-24_session", trades, {int(ref.time[0]): bar})
    [lines] = misses(window, {("C", "@"): (True, True), ("C", "I"): (False, True)})
    assert "V 50 vs 87" in lines[0]
    assert "    trades of size 37 (the volume gap): 1" in lines
    assert "'@I'" in lines[-1]
    assert "x 37 on ?" in lines[-1]


def test_an_empty_folder_says_what_to_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([str(tmp_path)]) == 1
    assert "record-alpaca.ps1" in capsys.readouterr().out
