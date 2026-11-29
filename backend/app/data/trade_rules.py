"""Learn which SIP trades set Alpaca's bar prices and volume, from its own 1m bars (A2a).

``uv run python -m app.data.trade_rules`` reads what ``scripts/record-alpaca.ps1`` saved in
``data/alpaca-recordings/`` (the user's machine only): pages of trades
(``trades_<SYMBOL>_<day>_<label>_p<n>.json``), the 1m bars of the same day
(``bars_<SYMBOL>_1Min_<day>*.json``) and Alpaca's names of the conditions
(``meta_conditions_trade_<tape>.json``). Alpaca's documentation cannot be read from the cloud
session, so its bars are the reference model: the flags of ``app.data.seconds.RULES`` are the
ones that rebuild those bars exactly.

The search is a coordinate ascent, tape by tape: every (tape, condition) starts as (price,
volume) = (yes, yes); one flag, or a pair, is flipped and kept when more fields match exactly (O, H,
L, C to the cent, V exactly, summed over the minutes), until no flip helps. It is fitted on every
recorded window but the ``confirm`` ones (2026-11-24: three-minute windows at the open, midday and
close of AAPL, tape C, SPY, tape B, and BRK.B, tape A, AAPL's whole session, an hour of SPY and of
BRK.B; an hour of each on 2026-11-25; the half day's close), and checked on a day it never sees:
an hour of each symbol on 2026-11-23. Every decision below is taken on the fitted windows only.

The report says how far the data supports each flag. A flag whose flip alone changes no field is
*undecided* and takes UNSEEN's value (a trade nobody has seen move the price does not), one flag at
a time, unless that loses a field: two undecided flags can be needed jointly (an opening print and
the official open at one price and time: one of them sets the open). Alpaca's update flag
(``u=...``) means the same on every tape, so a flag decided on one tape holds on all three. Two
flags are an *alias* when each flip alone loses fields but flipping both fits as well: the data
cannot tell the two conditions apart. An alias takes the values the other tape of its SIP plan
decides for both codes (tapes A and B share the CTA's codes), shown as an exception in the
verdict. Every mismatched minute is printed with its trades (and, for a volume
gap, the trades of exactly that size), as are the trades Alpaca marks as updated (``u``) and any
trade id repeated in a window. The pass criterion is fixed before the run: every checked
regular-hours minute matches on all five fields, and no unresolved alias involves conditions that
trade together in regular hours.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, cast
from zoneinfo import ZoneInfo

import numpy as np

from app.config import REPO_ROOT
from app.data.seconds import NS, UNSEEN, Combo, Rule, Trades, bars_from_trades, flags
from app.data.trading_calendar import nyse_hours
from app.models.bars import IntArray

RECORDINGS = REPO_ROOT / "data" / "alpaca-recordings"
CENT = 5e-5  # prices match to a fraction of a cent (they are quoted to 4 decimals at most)
CHECK = ("confirm",)
"""Labels of the windows that only check the rules (a day the fit never sees); the rest fit."""
PLAN = {"A": "CTA", "B": "CTA", "C": "UTP"}
"""The SIP plan of each tape: its condition codes and their meaning."""
FIELDS = "OHLCV"
NEW_YORK = ZoneInfo("America/New_York")
SHOWN = 40
"""Mismatched minutes printed with their trades (the rest are counted)."""
PAGE = re.compile(
    r"trades_(?P<symbol>[A-Z.]+)_(?P<day>\d{4}-\d\d-\d\d)_(?P<label>\w+?)_p(?P<n>\d+)\.json"
)

Key = tuple[str, str]
Flag = tuple[Key, int]
"""A (tape, condition) and which of its flags: 0 = sets the price, 1 = counts in the volume."""
Alias = tuple[Flag, Flag, bool]
"""Two flags the data cannot tell apart, and whether they trade together in regular hours."""


def _no_ids() -> IntArray:
    return np.empty(0, dtype=np.int64)


@dataclass
class Window:
    name: str
    trades: Trades
    minutes: dict[int, dict[str, Any]]  # minute start (UTC s) -> Alpaca's 1m bar
    ids: IntArray = field(default_factory=_no_ids)  # Alpaca's trade id per trade (-1 unknown)
    exchanges: list[str] = field(default_factory=list[str])
    updated: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    """The rows Alpaca marks as updated (``u``), as recorded."""

    @property
    def label(self) -> str:
        return self.name.rsplit("_", 1)[1]


def _load(path: Path) -> Any:  # noqa: ANN401 - JSON
    return json.loads(path.read_text(encoding="utf-8"))


def _concat(pages: list[Trades]) -> Trades:
    """Pages in time order as one: each page's combo indices mapped onto the union of combos."""
    index: dict[Combo, int] = {}
    combo = [
        np.array([index.setdefault(c, len(index)) for c in p.combos], dtype=np.int64)[p.combo]
        for p in pages
    ]
    return Trades(
        time_ns=np.concatenate([p.time_ns for p in pages]),
        price=np.concatenate([p.price for p in pages]),
        size=np.concatenate([p.size for p in pages]),
        combo=np.concatenate(combo),
        combos=tuple(index),
    )


def windows(folder: Path = RECORDINGS) -> list[Window]:
    groups: dict[tuple[str, str, str], list[tuple[int, Path]]] = {}
    fields: Counter[str] = Counter()
    for path in folder.glob("trades_*_p*.json"):
        m = PAGE.fullmatch(path.name)
        if m:
            groups.setdefault((m["symbol"], m["day"], m["label"]), []).append((int(m["n"]), path))
    out: list[Window] = []
    for (symbol, day, label), pages in sorted(groups.items()):
        loaded: list[Trades] = []
        ids: list[int] = []
        exchanges: list[str] = []
        updated: list[dict[str, Any]] = []
        for _, path in sorted(pages):  # one page of rows at a time: a session is ~100 MB of JSON
            rows: list[dict[str, Any]] = _load(path).get("trades") or []
            for row in rows:
                fields.update(row.keys())
                ids.append(int(row.get("i", -1)))
                exchanges.append(str(row.get("x", "")))
                if row.get("u"):
                    updated.append(row)
            loaded.append(Trades.from_rows(rows))
        bars = next(iter(sorted(folder.glob(f"bars_{symbol}_1Min_{day}*.json"))), None)
        trades = _concat(loaded)
        if not len(trades) or bars is None:
            continue
        rows = _load(bars)["bars"]
        stamps = [np.datetime64(str(b["t"]).rstrip("Z"), "s").astype(np.int64) for b in rows]
        minutes = dict(zip((int(s) for s in stamps), rows, strict=True))
        name = f"{symbol}_{day}_{label}"
        out.append(Window(name, trades, minutes, np.array(ids, np.int64), exchanges, updated))
    print("trade fields seen:", dict(fields))
    return out


def names(folder: Path = RECORDINGS) -> dict[Key, str]:
    """Alpaca's name of each (tape, condition), from its conditions list if it was recorded."""
    out: dict[Key, str] = {}
    for tape in "ABC":
        path = folder / f"meta_conditions_trade_{tape}.json"
        if not path.exists():
            continue
        body = _load(path)
        if isinstance(body, dict):
            for code, name in cast(dict[str, object], body).items():
                if isinstance(name, str):
                    out[(tape, code)] = name
        if not any(k[0] == tape for k in out):
            print(f"{path.name}: unexpected shape, starts {path.read_text(encoding='utf-8')[:160]}")
    return out


def regular(minute: int) -> bool:
    """The minute starting at ``minute`` (UTC s) is inside an NYSE regular session."""
    _, opens, closes = nyse_hours()
    i = int(np.searchsorted(opens, minute, side="right")) - 1
    return i >= 0 and minute < int(closes[i])


def checks(window: Window, rules: dict[Key, Rule]) -> dict[int, dict[str, bool]]:
    """Per whole minute of the window that Alpaca has a bar for: which fields the rebuilt 1m bar
    matches (all false when no trade of the minute sets the price)."""
    t = window.trades.time_ns
    # The recorder's windows are whole minutes (hh:mm:00 to the last minute's :59.999).
    first, last = int(t[0] // NS // 60), int(t[-1] // NS // 60)
    mine = bars_from_trades([window.trades], 60, rules)
    by_time = dict(zip(mine.time.tolist(), range(len(mine)), strict=True))
    out: dict[int, dict[str, bool]] = {}
    for minute in range(first * 60, (last + 1) * 60, 60):
        bar = window.minutes.get(minute)
        if bar is None:
            continue
        i = by_time.get(minute)
        out[minute] = (
            dict.fromkeys(FIELDS, False)
            if i is None
            else {
                "O": abs(mine.open[i] - bar["o"]) < CENT,
                "H": abs(mine.high[i] - bar["h"]) < CENT,
                "L": abs(mine.low[i] - bar["l"]) < CENT,
                "C": abs(mine.close[i] - bar["c"]) < CENT,
                "V": mine.volume[i] == float(bar["v"]),
            }
        )
    return out


def scored(
    window: Window, rules: dict[Key, Rule], skip: frozenset[int] = frozenset()
) -> Counter[str]:
    """Matches per field over the window's minutes (not those in ``skip``)."""
    score: Counter[str] = Counter()
    for minute, ok in checks(window, rules).items():
        if minute in skip:
            continue
        score["minutes"] += 1
        for f, good in ok.items():
            score[f] += good
        score["all"] += all(ok.values())
    return score


def total(ws: list[Window], rules: dict[Key, Rule]) -> int:
    """Fields matched over all minutes: a flip that fixes one field of a minute already counts."""
    return sum(sum(scored(w, rules)[f] for f in FIELDS) for w in ws)


def _tapes(w: Window) -> set[str]:
    return {z for z, _ in w.trades.combos}


def _flip(rules: dict[Key, Rule], move: tuple[Flag, ...]) -> dict[Key, Rule]:
    trial = dict(rules)
    for key, j in move:
        price, volume = trial[key]
        trial[key] = (not price, volume) if j == 0 else (price, not volume)
    return trial


def fit(ws: list[Window]) -> dict[Key, Rule]:
    """Each tape on its own windows: a tape's conditions only move its own symbols' bars."""
    rules: dict[Key, Rule] = {}
    for tape in sorted({z for w in ws for z in _tapes(w)}):
        mine = [w for w in ws if tape in _tapes(w)]
        keys = sorted(
            {(tape, c) for w in mine for z, cs in w.trades.combos if z == tape for c in cs}
        )
        rules.update(_fit_tape(mine, keys))
    return rules


def _fit_tape(ws: list[Window], keys: list[Key]) -> dict[Key, Rule]:
    rules: dict[Key, Rule] = dict.fromkeys(keys, (True, True))
    best = total(ws, rules)
    # Single flips, then pairs: two conditions can spoil the same field together (an odd lot and
    # an official print both raising the high), and neither flip alone helps.
    moves: list[tuple[Flag, ...]] = [((k, j),) for k in keys for j in (0, 1)]
    moves += [((a, j), (b, j)) for j in (0, 1) for i, a in enumerate(keys) for b in keys[i + 1 :]]
    improved = True
    while improved:
        improved = False
        for move in moves:
            trial = _flip(rules, move)
            score = total(ws, trial)
            if score > best:
                rules, best, improved = trial, score, True
    return rules


def support(ws: list[Window], rules: dict[Key, Rule]) -> dict[Flag, int]:
    """Fields lost over every window when one flag is flipped alone: > 0 the data supports the
    flag, 0 it is undecided, < 0 a checked window contradicts it."""
    out: dict[Flag, int] = {}
    for key in rules:
        mine = [w for w in ws if key[0] in _tapes(w)]
        best = total(mine, rules)
        for j in (0, 1):
            out[(key, j)] = best - total(mine, _flip(rules, ((key, j),)))
    return out


def settle(ws: list[Window], rules: dict[Key, Rule], lost: dict[Flag, int]) -> dict[Key, Rule]:
    """Undecided flags take UNSEEN's value one at a time, each kept only if no field is lost."""
    out = dict(rules)
    for (key, j), fields in sorted(lost.items()):
        if fields or out[key][j] == UNSEEN[j]:
            continue
        mine = [w for w in ws if key[0] in _tapes(w)]
        trial = _flip(out, ((key, j),))
        if total(mine, trial) == total(mine, out):
            out = trial
    return out


def share_updates(rules: dict[Key, Rule], lost: dict[Flag, int]) -> dict[Key, Rule]:
    """An update flag (``u=...``, Alpaca's, not the exchange's) decided on one tape holds on every
    tape where it is undecided or never met; tapes that disagree keep their own."""
    out = dict(rules)
    for code in sorted({c for _, c in rules if c.startswith("u=")}):
        for j in (0, 1):
            decided = {
                rules[(t, code)][j] for t in PLAN if (t, code) in rules and lost[((t, code), j)] > 0
            }
            if len(decided) != 1:
                continue
            value = decided.pop()
            for tape in PLAN:
                key = (tape, code)
                if key not in rules or lost[(key, j)] == 0:
                    price, volume = out.get(key, UNSEEN)
                    out[key] = (value, volume) if j == 0 else (price, value)
    return out


def _keys_per_minute(w: Window) -> dict[int, set[Key]]:
    """The (tape, condition) of the trades of each minute (UTC s)."""
    n = len(w.trades.combos)
    both = np.unique(w.trades.time_ns // (60 * NS) * n + w.trades.combo)
    out: dict[int, set[Key]] = {}
    for k in range(len(both)):
        tape, codes = w.trades.combos[int(both[k] % n)]
        out.setdefault(int(both[k] // n) * 60, set()).update((tape, x) for x in codes)
    return out


def _together(ws: list[Window]) -> dict[tuple[Key, Key], bool]:
    """Pairs of conditions traded in one minute, and whether one such minute is regular hours."""
    out: dict[tuple[Key, Key], bool] = {}
    for w in ws:
        for minute, keys in _keys_per_minute(w).items():
            ordered = sorted(keys)
            inside = regular(minute)
            for i, a in enumerate(ordered):
                for b in ordered[i + 1 :]:
                    out[(a, b)] = out.get((a, b), False) or inside
    return out


def aliases(ws: list[Window], rules: dict[Key, Rule], lost: dict[Flag, int]) -> list[Alias]:
    """Pairs of flags, each supported alone, whose joint flip fits every window as well."""
    out: list[Alias] = []
    for (a, b), inside in sorted(_together(ws).items()):
        if a not in rules or b not in rules:
            continue
        mine = [w for w in ws if a[0] in _tapes(w)]
        best = total(mine, rules)
        out += [
            ((a, j), (b, j), inside)
            for j in (0, 1)
            if lost[(a, j)] > 0
            and lost[(b, j)] > 0
            and total(mine, _flip(rules, ((a, j), (b, j)))) == best
        ]
    return out


def resolve(
    ws: list[Window], rules: dict[Key, Rule], lost: dict[Flag, int], found: list[Alias]
) -> tuple[dict[Key, Rule], dict[tuple[Flag, Flag], str]]:
    """Each alias takes the values the other tape of its plan decides for both codes; returns the
    rules and the tape each resolved alias followed."""
    out, done = dict(rules), dict[tuple[Flag, Flag], str]()
    for (a, j), (b, _), _ in found:
        for tape in sorted(t for t, plan in PLAN.items() if plan == PLAN[a[0]] and t != a[0]):
            ka, kb = (tape, a[1]), (tape, b[1])
            if ka not in rules or kb not in rules or lost[(ka, j)] <= 0 or lost[(kb, j)] <= 0:
                continue
            want, now = (rules[ka][j], rules[kb][j]), (out[a][j], out[b][j])
            if want == (not now[0], not now[1]):
                out = _flip(out, ((a, j), (b, j)))
            if want in (now, (not now[0], not now[1])):
                done[((a, j), (b, j))] = tape
                break
    return (out, done) if total(ws, out) == total(ws, rules) else (rules, {})


def evidence(ws: list[Window]) -> tuple[Counter[Combo], Counter[Combo]]:
    """Trades per (tape, conditions), and those priced outside their minute's high-low."""
    seen: Counter[Combo] = Counter()
    outside: Counter[Combo] = Counter()
    for w in ws:
        stamps = np.array(sorted(w.minutes), dtype=np.int64)
        if not len(stamps):
            continue
        high = np.array([float(w.minutes[int(s)]["h"]) for s in stamps])
        low = np.array([float(w.minutes[int(s)]["l"]) for s in stamps])
        minute = w.trades.time_ns // NS // 60 * 60
        at = np.clip(np.searchsorted(stamps, minute), 0, len(stamps) - 1)
        p = w.trades.price
        out = (stamps[at] == minute) & ((p < low[at] - CENT) | (p > high[at] + CENT))
        count = np.bincount(w.trades.combo, minlength=len(w.trades.combos))
        off = np.bincount(w.trades.combo[out], minlength=len(w.trades.combos))
        for i, combo in enumerate(w.trades.combos):
            seen[combo] += int(count[i])
            outside[combo] += int(off[i])
    return seen, outside


def dropped_volume(ws: list[Window], rules: dict[Key, Rule]) -> float:
    """Share of the volume in seconds without a price-setting trade (no 1s bar holds it)."""
    kept = everything = 0.0
    for w in ws:
        _, volume_ok = flags(w.trades, rules)
        everything += float(w.trades.size[volume_ok].sum())
        kept += float(bars_from_trades([w.trades], 1, rules).volume.sum())
    return 1.0 - kept / everything if everything else 0.0


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"


def _combo_rule(combo: Combo, rules: dict[Key, Rule]) -> Rule:
    tape, codes = combo
    each = [rules.get((tape, c), UNSEEN) for c in codes]
    return all(r[0] for r in each), all(r[1] for r in each)


def _quoted(codes: tuple[str, ...]) -> str:
    return "'" + "".join(c if len(c) == 1 else f"+{c}" for c in codes) + "'"


def _clock(ns: int) -> str:
    return datetime.fromtimestamp(ns / NS, NEW_YORK).strftime("%H:%M:%S.%f")


def _trade(w: Window, i: int) -> str:
    """One trade: New York time, tape and conditions, price, size, exchange and id."""
    tape, codes = w.trades.combos[int(w.trades.combo[i])]
    x = w.exchanges[i] if i < len(w.exchanges) else "?"
    ident = int(w.ids[i]) if i < len(w.ids) else -1
    return (
        f"{_clock(int(w.trades.time_ns[i]))} {tape} {_quoted(codes):8} {w.trades.price[i]:.4f}"
        f" x {w.trades.size[i]:.0f} on {x} (id {ident})"
    )


def misses(w: Window, rules: dict[Key, Rule]) -> list[list[str]]:
    """Each mismatched minute: a header line, one line per (tape, conditions) traded in it, and for
    a volume gap the trades of exactly that size."""
    mine = bars_from_trades([w.trades], 60, rules)
    by_time = dict(zip(mine.time.tolist(), range(len(mine)), strict=True))
    minute_of = w.trades.time_ns // NS // 60 * 60
    out: list[list[str]] = []
    for minute, ok in checks(w, rules).items():
        if all(ok.values()):
            continue
        bar, i = w.minutes[minute], by_time.get(minute)
        ours: dict[str, float] = {}
        if i is not None:
            values = (mine.open[i], mine.high[i], mine.low[i], mine.close[i], mine.volume[i])
            ours = {f: float(v) for f, v in zip(FIELDS, values, strict=True)}
        diff = ", ".join(
            f"{f} {float(bar[f.lower()]):.{0 if f == 'V' else 4}f} vs "
            + (f"{ours[f]:.{0 if f == 'V' else 4}f}" if f in ours else "no bar")
            for f in FIELDS
            if not ok[f]
        )
        clock = datetime.fromtimestamp(minute, NEW_YORK).strftime("%H:%M")
        new = any(k not in rules for k in _keys_per_minute(w).get(minute, set()))
        lines = [
            f"{w.name} {clock} NY ({'regular' if regular(minute) else 'extended'})"
            f"{' [a condition the fit never met]' if new else ''}: {diff}"
        ]
        here = minute_of == minute
        traded = np.unique(w.trades.combo[here])
        for k in range(len(traded)):
            m = here & (w.trades.combo == traded[k])
            combo = w.trades.combos[int(traded[k])]
            price, volume = _combo_rule(combo, rules)
            p = w.trades.price[m]
            lines.append(
                f"    {combo[0]} {_quoted(combo[1]):8} {int(m.sum()):6} trades, size "
                f"{w.trades.size[m].sum():9.0f}, {p.min():.4f}-{p.max():.4f}, "
                f"price {_yes(price)}, volume {_yes(volume)}"
            )
        if not ok["V"] and "V" in ours:
            gap = abs(ours["V"] - float(bar["v"]))
            same = np.flatnonzero(here & (w.trades.size == gap))  # sizes are whole shares
            lines.append(f"    trades of size {gap:.0f} (the volume gap): {len(same)}")
            lines += [f"      {_trade(w, int(j))}" for j in same[:6]]
        out.append(lines)
    return out


def _print_rules(
    rules: dict[Key, Rule], lost: dict[Flag, int], label: dict[Key, str], seen: Counter[Combo]
) -> None:
    codes: Counter[Key] = Counter()
    for (tape, cs), n in seen.items():
        for c in cs:
            codes[(tape, c)] += n
    mark = {1: "", 0: "?", -1: "!"}
    print(
        "\n? = undecided (no field changes when flipped: UNSEEN's value unless needed jointly),"
        " ! = a check contradicts"
    )
    print("tape cond name                                 trades  price  volume")
    for key in sorted(codes):
        rule = rules.get(key)
        flag = (
            "unseen"
            if rule is None
            else f"{_yes(rule[0]) + mark[int(np.sign(lost[(key, 0)]))]:6} "
            f"{_yes(rule[1]) + mark[int(np.sign(lost[(key, 1)]))]}"
        )
        print(f"{key[0]:4} {key[1]:4} {label.get(key, '')[:36]:36} {codes[key]:7}  {flag}")


def _print_aliases(
    ws: list[Window], found: list[Alias], resolved: dict[tuple[Flag, Flag], str]
) -> None:
    print("\naliases (each flip alone loses fields, both together do not):")
    if not found:
        print("  none")
    for a, b, inside in found:
        tape = resolved.get((a, b))
        print(
            f"  {'price' if a[1] == 0 else 'volume'}: {a[0][0]}{a[0][1]!r} and {b[0][0]}"
            f"{b[0][1]!r} ({'together in regular hours' if inside else 'only out of hours'}); "
            + (f"resolved as on tape {tape}" if tape else "unresolved")
        )
        for key in (a[0], b[0]):
            for w in ws:
                hits = [
                    i for i, (z, cs) in enumerate(w.trades.combos) if z == key[0] and key[1] in cs
                ]
                rows = np.flatnonzero(np.isin(w.trades.combo, hits))
                for j in rows[:6]:
                    print(f"      {w.name} {_trade(w, int(j))}")


def _print_combos(seen: Counter[Combo], outside: Counter[Combo], rules: dict[Key, Rule]) -> None:
    print("\ntape conditions  trades  outside-HL  price  volume")
    for combo in sorted(seen):
        price, volume = _combo_rule(combo, rules)
        print(
            f"{combo[0]:4} {_quoted(combo[1]):10} {seen[combo]:7} {outside[combo]:10}"
            f"  {_yes(price):6} {_yes(volume)}"
        )


def _print_windows(
    ws: list[Window], train: list[Window], rules: dict[Key, Rule]
) -> tuple[int, int, int]:
    """The score per window, regular hours apart; returns the checked regular minutes, those that
    match on all five fields, and those holding a condition the fit never met."""
    fit_names = {w.name for w in train}
    print("\nwindow                         regular  O    H    L    C    V    all  | out  all  fit")
    held = good = new = 0
    for w in ws:
        extended = frozenset(m for m in w.minutes if not regular(m))
        s = scored(w, rules, extended)
        o = scored(w, rules, frozenset(w.minutes) - extended)
        print(
            f"{w.name:30} {s['minutes']:7} {s['O']:4} {s['H']:4} {s['L']:4} {s['C']:4} "
            f"{s['V']:4} {s['all']:4}  | {o['minutes']:3} {o['all']:4}  {_yes(w.name in fit_names)}"
        )
        if w.name not in fit_names:
            held += s["minutes"]
            good += s["all"]
            per = _keys_per_minute(w)
            new += sum(
                1
                for m in checks(w, rules)
                if m not in extended and any(k not in rules for k in per.get(m, set()))
            )
    return held, good, new


def _print_updates(ws: list[Window]) -> None:
    rows = [(w, r) for w in ws for r in w.updated]
    print(f"\ntrades Alpaca marks as updated (u): {len(rows)}")
    for w, r in rows:
        stamp = int(np.datetime64(str(r["t"]).rstrip("Z"), "ns").astype(np.int64))
        print(
            f"  {w.name} {_clock(stamp)} u={r.get('u')} c={r.get('c')} p={r.get('p')}"
            f" s={r.get('s')} x={r.get('x')} i={r.get('i')}"
        )


def _print_duplicates(ws: list[Window]) -> None:
    print("\ntrade ids repeated in a window (exchange, id):")
    found = False
    for w in ws:
        counts = Counter(zip(w.exchanges, w.ids.tolist(), strict=True))
        twice = [(key, n) for key, n in counts.items() if n > 1 and key[1] >= 0]
        if twice:
            found = True
            print(f"  {w.name}: {len(twice)} ids, e.g. {twice[:5]}")
    if not found:
        print("  none")


def main(argv: list[str] | None = None) -> int:
    folder = Path(argv[0]) if argv else RECORDINGS
    ws = windows(folder)
    if not ws:
        print(f"No trades recordings in {folder}: run scripts/record-alpaca.ps1 first.")
        return 1
    train = [w for w in ws if w.label not in CHECK]
    fitted = fit(train)
    rules = settle(train, fitted, support(train, fitted))
    rules = share_updates(rules, support(train, rules))
    decided = support(train, rules)
    found = aliases(train, rules, decided)
    rules, resolved = resolve(train, rules, decided, found)
    lost = support(ws, rules)  # on every window: a check that contradicts a flag shows here
    seen, outside = evidence(ws)
    _print_rules(rules, lost, names(folder), seen)
    _print_aliases(ws, found, resolved)
    _print_combos(seen, outside, rules)
    held, good, new = _print_windows(ws, train, rules)
    _print_updates(ws)
    _print_duplicates(ws)

    shown = [lines for w in ws for lines in misses(w, rules)]
    print(f"\nmismatched minutes: {len(shown)}")
    for lines in shown[:SHOWN]:
        print("\n".join(lines))
    if len(shown) > SHOWN:
        print(f"... and {len(shown) - SHOWN} more")

    print(f"\nvolume in seconds without a price trade: {100 * dropped_volume(ws, rules):.3f} %")
    blocking = [a for a in found if a[2] and (a[0], a[1]) not in resolved]
    verdict = held > 0 and good == held and not blocking
    exceptions = "; ".join(
        f"{a[0][0]}{a[0][1]!r}/{b[0][0]}{b[0][1]!r} as on tape {t}"
        for (a, b), t in resolved.items()
    )
    print(
        f"checked regular-hours minutes matching on all five fields: {good} of {held}"
        f" ({new} with a condition the fit never met); unresolved aliases in regular hours:"
        f" {len(blocking)}; exceptions: {exceptions or 'none'} -> {'PASS' if verdict else 'FAIL'}"
    )
    print("RULES =", {f"{k[0]}{k[1]}": v for k, v in sorted(rules.items())})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
