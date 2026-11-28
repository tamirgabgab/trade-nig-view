"""Learn which SIP trades set Alpaca's bar prices and volume, from its own 1m bars (A2a).

``uv run python -m app.data.trade_rules`` reads what ``scripts/record-alpaca.ps1`` saved in
``data/alpaca-recordings/`` (the user's machine only): pages of trades
(``trades_<SYMBOL>_<day>_<label>_p<n>.json``) and the 1m bars of the same day
(``bars_<SYMBOL>_1Min_<day>*.json``). Alpaca's documentation cannot be read from the cloud
session, so its bars are the reference model: the flags of ``app.data.seconds.RULES`` are the
ones that rebuild those bars exactly.

The search is a coordinate ascent, tape by tape: every (tape, condition) starts as (price,
volume) = (yes, yes); one flag, or a pair, is flipped and kept when more fields match exactly (O, H,
L, C to the cent, V exactly, summed over the minutes), until no flip helps. It is fitted on the
opening and midday windows of AAPL (tape C), SPY (tape B) and BRK.B (tape A) and checked on the
closing windows and the half day, which it never saw. The report lists the flags, the evidence
(trades priced outside their minute's high-low cannot set the price), the matches per window, the
fields the trades carry, and the share of the volume in seconds without a price-setting trade
(dropped from the 1s bars).
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.config import REPO_ROOT
from app.data.seconds import NS, Rule, Trades, bars_from_trades, flags

RECORDINGS = REPO_ROOT / "data" / "alpaca-recordings"
CENT = 5e-5  # prices match to a fraction of a cent (they are quoted to 4 decimals at most)
FIT = ("open", "mid")
"""Windows the rules are fitted on (every tape); the close and the half day check them."""
PAGE = re.compile(
    r"trades_(?P<symbol>[A-Z.]+)_(?P<day>\d{4}-\d\d-\d\d)_(?P<label>\w+?)_p(?P<n>\d+)\.json"
)


@dataclass
class Window:
    name: str
    trades: Trades
    minutes: dict[int, dict[str, Any]]  # minute start (UTC s) -> Alpaca's 1m bar


def _load(path: Path) -> Any:  # noqa: ANN401 - JSON
    return json.loads(path.read_text(encoding="utf-8"))


def windows(folder: Path = RECORDINGS) -> list[Window]:
    groups: dict[tuple[str, str, str], list[tuple[int, Path]]] = {}
    fields: Counter[str] = Counter()
    for path in folder.glob("trades_*_p*.json"):
        m = PAGE.fullmatch(path.name)
        if m:
            groups.setdefault((m["symbol"], m["day"], m["label"]), []).append((int(m["n"]), path))
    out: list[Window] = []
    for (symbol, day, label), pages in sorted(groups.items()):
        rows: list[dict[str, Any]] = []
        for _, path in sorted(pages):
            rows += _load(path).get("trades") or []
        for row in rows:
            fields.update(row.keys())
        bars = next(iter(sorted(folder.glob(f"bars_{symbol}_1Min_{day}*.json"))), None)
        if not rows or bars is None:
            continue
        stamps = [
            np.datetime64(str(b["t"]).rstrip("Z"), "s").astype(np.int64)
            for b in _load(bars)["bars"]
        ]
        minutes = dict(zip((int(s) for s in stamps), _load(bars)["bars"], strict=True))
        out.append(Window(f"{symbol}_{day}_{label}", Trades.from_rows(rows), minutes))
    print("trade fields seen:", dict(fields))
    return out


def scored(window: Window, rules: dict[tuple[str, str], Rule]) -> Counter[str]:
    """Matches of the rebuilt 1m bars with Alpaca's, per field, over the window's whole minutes."""
    t = window.trades.time_ns
    # The recorder's windows are whole minutes (hh:mm:00 to hh:mm+3 minus a millisecond).
    first, last = int(t[0] // NS // 60), int(t[-1] // NS // 60)
    mine = bars_from_trades([window.trades], 60, rules)
    by_time = dict(zip(mine.time.tolist(), range(len(mine)), strict=True))
    score: Counter[str] = Counter()
    for minute in range(first, last + 1):
        bar = window.minutes.get(minute * 60)
        if bar is None:
            continue
        score["minutes"] += 1
        i = by_time.get(minute * 60)
        if i is None:
            continue
        ok = {
            "O": abs(mine.open[i] - bar["o"]) < CENT,
            "H": abs(mine.high[i] - bar["h"]) < CENT,
            "L": abs(mine.low[i] - bar["l"]) < CENT,
            "C": abs(mine.close[i] - bar["c"]) < CENT,
            "V": mine.volume[i] == float(bar["v"]),
        }
        for field, good in ok.items():
            score[field] += good
        score["all"] += all(ok.values())
    return score


def total(ws: list[Window], rules: dict[tuple[str, str], Rule]) -> int:
    """Fields matched over all minutes: a flip that fixes one field of a minute already counts."""
    return sum(sum(scored(w, rules)[f] for f in "OHLCV") for w in ws)


def fit(ws: list[Window]) -> dict[tuple[str, str], Rule]:
    """Each tape on its own windows: a tape's conditions only move its own symbols' bars."""
    rules: dict[tuple[str, str], Rule] = {}
    for tape in sorted({z for w in ws for z, _ in w.trades.combos}):
        mine = [w for w in ws if any(z == tape for z, _ in w.trades.combos)]
        rules.update(
            _fit_tape(
                mine,
                sorted(
                    {(tape, c) for w in mine for z, cs in w.trades.combos if z == tape for c in cs}
                ),
            )
        )
    return rules


def _fit_tape(ws: list[Window], keys: list[tuple[str, str]]) -> dict[tuple[str, str], Rule]:
    rules: dict[tuple[str, str], Rule] = dict.fromkeys(keys, (True, True))
    best = total(ws, rules)
    # Single flips, then pairs: two conditions can spoil the same field together (an odd lot and
    # an official print both raising the high), and neither flip alone helps.
    moves = [((k, j),) for k in keys for j in (0, 1)]
    moves += [((a, j), (b, j)) for j in (0, 1) for i, a in enumerate(keys) for b in keys[i + 1 :]]
    improved = True
    while improved:
        improved = False
        for move in moves:
            trial = dict(rules)
            for key, j in move:
                price, volume = trial[key]
                trial[key] = (not price, volume) if j == 0 else (price, not volume)
            score = total(ws, trial)
            if score > best:
                rules, best, improved = trial, score, True
    return rules


def evidence(ws: list[Window]) -> tuple[Counter[tuple[str, str]], Counter[tuple[str, str]]]:
    """Trades per (tape, condition), and those priced outside their minute's high-low."""
    seen: Counter[tuple[str, str]] = Counter()
    outside: Counter[tuple[str, str]] = Counter()
    for w in ws:
        for i in range(len(w.trades)):
            bar = w.minutes.get(int(w.trades.time_ns[i] // NS // 60 * 60))
            out = bar is not None and not (bar["l"] - CENT <= w.trades.price[i] <= bar["h"] + CENT)
            tape, codes = w.trades.combos[int(w.trades.combo[i])]
            for c in codes:
                seen[(tape, c)] += 1
                outside[(tape, c)] += out
    return seen, outside


def dropped_volume(ws: list[Window], rules: dict[tuple[str, str], Rule]) -> float:
    """Share of the volume in seconds without a price-setting trade (no 1s bar holds it)."""
    kept = everything = 0.0
    for w in ws:
        _, volume_ok = flags(w.trades, rules)
        everything += float(w.trades.size[volume_ok].sum())
        kept += float(bars_from_trades([w.trades], 1, rules).volume.sum())
    return 1.0 - kept / everything if everything else 0.0


def main(argv: list[str] | None = None) -> int:
    folder = Path(argv[0]) if argv else RECORDINGS
    ws = windows(folder)
    if not ws:
        print(f"No trades recordings in {folder}: run scripts/record-alpaca.ps1 first.")
        return 1
    train = [w for w in ws if w.name.endswith(FIT)]
    rules = fit(train)
    seen, outside = evidence(ws)
    print("\ntape cond  trades  outside-HL  price volume")
    for key in sorted(seen):
        rule = rules.get(key)
        flag = (
            "unseen"
            if rule is None
            else f"{'yes' if rule[0] else 'no ':5} {'yes' if rule[1] else 'no'}"
        )
        print(f"{key[0]:4} {key[1]:4} {seen[key]:7} {outside[key]:10}  {flag}")
    print("\nwindow                               minutes  O    H    L    C    V    all  (fit)")
    for w in ws:
        s = scored(w, rules)
        print(
            f"{w.name:36} {s['minutes']:7} {s['O']:4} {s['H']:4} {s['L']:4} {s['C']:4} "
            f"{s['V']:4} {s['all']:4}  {'yes' if w in train else 'no'}"
        )
    print(f"\nvolume in seconds without a price trade: {100 * dropped_volume(ws, rules):.3f} %")
    print("RULES =", {f"{k[0]}{k[1]}": v for k, v in sorted(rules.items())})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
