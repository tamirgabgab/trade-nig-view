"""Probe Alpaca's auctions and trading statuses (E7, E8; CLAUDE.md section 10, ADR 0040).

Runs on the user's machine (the data hosts are not reachable from the cloud), from ``backend/``::

    uv run python ../scripts/alpaca_auctions_probe.py

The REST part answers at any hour; the stream part needs market hours (16:30 to 23:00 Israel
time), when some symbol in the market is halted now and then. Each answer is one line of
``data/alpaca-auctions-probe.txt``:

1. auctions REST: the path, the fields, two days of a NYSE, a Nasdaq and a NYSE Arca symbol, and
   every condition code and venue seen over 60 days;
2. how far back the auctions go (January of each year from 2005), and what ``feed`` changes;
3. paging: a year of every US symbol of the universe in one request chain (days, pages, seconds);
4. the official price: each candidate rule's gap to Yahoo's daily open and close and to
   Alpaca's daily bar, over 60 days;
5. the auction share of the day's volume (the listing venue's prints against the day's volume);
6. ``iex``: statuses and LULD beside 30 trade symbols, for the universe's US symbols (the cap?)
   and for ``*``;
7. ``delayed_sip``: statuses for ``*``; then 120 s of both connections (fields, codes, lag).

REST bodies go to ``data/alpaca-recordings/auctions-*.json`` and the stream frames to
``data/alpaca-recordings/stream-statuses-*.jsonl`` (never committed: the data is the exchanges').
Market data only: the two data hosts, no trading or account endpoint.
"""

from __future__ import annotations

import statistics
import sys
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx2
import pandas as pd
from alpaca_stream_probe import (
    DATA,
    RECORDINGS,
    STREAM_SYMBOLS,
    Frame,
    Probe,
    Tape,
    ask,
    brief,
    lag_s,
    receive,
)
from websockets.sync.client import ClientConnection

from app.config import REPO_ROOT, get_settings
from app.data.providers import yahoo
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe

REPORT = REPO_ROOT / "data" / "alpaca-auctions-probe.txt"
# A NYSE stock, a Nasdaq stock, a NYSE Arca ETF, and one more of each of the first two.
SAMPLE = ["JPM", "AAPL", "SPY", "XOM", "MSFT"]
VENUE = {"NYSE": "N", "NASDAQ": "Q", "NYSE Arca": "P"}  # Alpaca's exchange codes
DAYS = 60
LISTEN_S = 120.0
OK = 200

Entry = dict[str, Any]


def conditions(e: Entry) -> set[str]:
    c = e.get("c")
    return set(c) if isinstance(c, list) else {str(c)}


def entries(day: Frame, side: str) -> list[Entry]:
    return list(day.get(side) or [])


def show(e: Entry) -> str:
    return f"{e.get('x')}:{'/'.join(sorted(conditions(e)))} {e.get('p')}x{e.get('s', '-')}"


class Rest:
    def __init__(self, probe: Probe, client: httpx2.Client) -> None:
        self._probe, self._client = probe, client

    def auctions(
        self, symbols: list[str], start: str, end: str, record: str = "", **extra: str
    ) -> tuple[int, dict[str, list[Frame]], int, float]:
        """Every page: (status, days per symbol, pages, seconds)."""
        params: dict[str, str] = {"symbols": ",".join(symbols), "start": start, "end": end}
        params |= {"limit": "10000", **extra}
        found: dict[str, list[Frame]] = {}
        pages, began = 0, time.monotonic()
        while True:
            r = self._client.get("/v2/stocks/auctions", params=params)
            pages += 1
            if record and pages == 1:
                self._probe.files[RECORDINGS / f"auctions-{record}.json"] = r.text
            if not r.is_success:
                return r.status_code, {"error": [{"text": r.text[:200]}]}, pages, 0.0
            body: dict[str, Any] = r.json()
            for symbol, days in (body.get("auctions") or {}).items():
                found.setdefault(symbol, []).extend(days)
            token = body.get("next_page_token")
            if not token:
                return r.status_code, found, pages, time.monotonic() - began
            params["page_token"] = str(token)

    def get(self, path: str, **params: str) -> httpx2.Response:
        return self._client.get(path, params=params)

    def daily(self, symbol: str, start: str, end: str) -> dict[str, Frame]:
        params = {"timeframe": "1Day", "start": start, "end": end, "feed": "sip"}
        params |= {"adjustment": "raw", "limit": "10000"}
        r = self.get(f"/v2/stocks/{symbol}/bars", **params)
        bars: list[Frame] = r.json().get("bars") or [] if r.is_success else []
        return {str(b["t"])[:10]: b for b in bars}


def window(days: int) -> tuple[str, str]:
    # End yesterday: the auctions of today may not be complete, and Basic serves SIP 15 min late.
    end = datetime.now(UTC).date() - timedelta(days=1)
    return (end - timedelta(days=days * 7 // 5 + 7)).isoformat(), end.isoformat()


def fields(rest: Rest, probe: Probe) -> str:
    start, end = window(5)
    code, found, _, _ = rest.auctions(SAMPLE[:3], start, end, record="sample")
    if code != OK:
        return f"{code} {found}"
    parts = [f"GET /v2/stocks/auctions -> 200; symbols {sorted(found)}"]
    parts += [
        f"{symbol} {day.get('d')} keys {sorted(day)}: open "
        + ", ".join(show(e) for e in entries(day, "o"))
        + " | close "
        + ", ".join(show(e) for e in entries(day, "c"))
        for symbol, days in found.items()
        for day in days[-2:]
    ]
    one = next((e for days in found.values() for d in days for e in entries(d, "o")), {})
    parts.append(f"entry fields {sorted(one)}")
    probe.line("1a sample", parts[0])
    for p in parts[1:-1]:
        probe.line("", p)
    return parts[-1]


def tallies(rest: Rest) -> str:
    start, end = window(DAYS)
    _, found, _, _ = rest.auctions(SAMPLE, start, end)
    seen: dict[str, Counter[str]] = {"o": Counter(), "c": Counter()}
    for days in found.values():
        for day in days:
            for side, tally in seen.items():
                for e in entries(day, side):
                    tally.update(f"{e.get('x')}:{c}" for c in conditions(e))
    return f"open {dict(seen['o'].most_common(20))} | close {dict(seen['c'].most_common(20))}"


def depth(rest: Rest) -> str:
    parts: list[str] = []
    for year in (2005, 2008, 2012, 2015, 2016, 2017, 2020):
        code, found, _, _ = rest.auctions(["SPY"], f"{year}-01-01", f"{year}-01-31")
        parts.append(f"{year}: {len(found.get('SPY', []))} days" if code == OK else f"{code}")
    return ", ".join(parts)


def feeds(rest: Rest) -> str:
    start, end = window(5)
    parts: list[str] = []
    for feed in ("", "sip", "iex", "delayed_sip"):
        extra = {"feed": feed} if feed else {}
        code, found, _, _ = rest.auctions(["SPY"], start, end, **extra)
        days = found.get("SPY", [])
        last = days[-1] if days else {}
        parts.append(
            f"feed={feed or '(none)'}: {code}, {len(days)} days, "
            f"{len(last.get('o') or [])} open entries"
        )
    single = rest.get("/v2/stocks/SPY/auctions", start=start, end=end)
    parts.append(f"single-symbol path /v2/stocks/SPY/auctions: {single.status_code}")
    return "; ".join(parts)


def paging(rest: Rest, symbols: list[str]) -> str:
    year = datetime.now(UTC).year - 1
    code, found, pages, seconds = rest.auctions(symbols, f"{year}-01-01", f"{year}-12-31")
    if code != OK:
        return f"{code} {found}"
    days = sum(len(d) for d in found.values())
    missing = [s for s in symbols if s not in found]
    return (
        f"{year}, {len(symbols)} symbols: {days} symbol-days in {pages} pages, {seconds:.1f} s; "
        f"no auctions for {missing}"
    )


def pick(side: list[Entry], venue: str, wanted: set[str]) -> Entry | None:
    hits = [e for e in side if e.get("x") == venue and conditions(e) & wanted]
    return hits[-1] if hits else None


def largest(side: list[Entry]) -> Entry | None:
    return max(side, key=lambda e: float(e.get("s") or 0), default=None)


RULES: dict[str, Callable[[list[Entry], str, str], Entry | None]] = {
    "listing print O/6": lambda s, v, k: pick(s, v, {"O"} if k == "o" else {"6"}),
    "listing official Q/M": lambda s, v, k: pick(s, v, {"Q"} if k == "o" else {"M"}),
    "listing any": lambda s, v, k: pick(s, v, {"O", "Q", "6", "M"}),
    "largest size anywhere": lambda s, v, k: largest(s),
}


def bp(a: float, b: float) -> float:
    return (a / b - 1) * 1e4


def spread(gaps: list[float]) -> str:
    if not gaps:
        return "none"
    worst = max(gaps, key=abs)
    return f"median |gap| {statistics.median(abs(g) for g in gaps):.2f}bp, worst {worst:+.1f}bp"


def official(rest: Rest, probe: Probe, venues: dict[str, str]) -> str:
    start, end = window(DAYS)
    _, found, _, _ = rest.auctions(SAMPLE, start, end)
    first = date.fromisoformat(start)
    for symbol in SAMPLE:
        venue = venues.get(symbol, "?")
        history = yahoo._yfinance_daily(symbol, first, date.fromisoformat(end) + timedelta(days=1))
        index = pd.DatetimeIndex(history.index) if not history.empty else pd.DatetimeIndex([])
        y_open = {
            str(t.date()): float(v) for t, v in zip(index, history.get("Open", []), strict=False)
        }
        y_close = {
            str(t.date()): float(v) for t, v in zip(index, history.get("Close", []), strict=False)
        }
        bars = rest.daily(symbol, start, end)
        for name, rule in RULES.items():
            gaps: dict[str, list[float]] = {k: [] for k in ("yo", "yc", "ao", "ac")}
            missed = 0
            for day in found.get(symbol, []):
                d = str(day.get("d"))
                o, c = rule(entries(day, "o"), venue, "o"), rule(entries(day, "c"), venue, "c")
                if o is None or c is None:
                    missed += 1
                    continue
                po, pc = float(o["p"]), float(c["p"])
                if d in y_open:
                    gaps["yo"].append(bp(po, y_open[d]))
                    gaps["yc"].append(bp(pc, y_close[d]))
                if d in bars:
                    gaps["ao"].append(bp(po, float(bars[d]["o"])))
                    gaps["ac"].append(bp(pc, float(bars[d]["c"])))
            probe.line(
                f"4 {symbol} ({venue})",
                f"{name}: missed {missed} days; vs Yahoo open {spread(gaps['yo'])}, close "
                f"{spread(gaps['yc'])}; vs Alpaca bar open {spread(gaps['ao'])}, close "
                f"{spread(gaps['ac'])}",
            )
    return "one line per symbol and rule above"


def share(rest: Rest, venues: dict[str, str]) -> str:
    start, end = window(DAYS)
    _, found, _, _ = rest.auctions(SAMPLE, start, end)
    parts: list[str] = []
    for symbol in SAMPLE:
        bars = rest.daily(symbol, start, end)
        opens: list[float] = []
        closes: list[float] = []
        for day in found.get(symbol, []):
            bar = bars.get(str(day.get("d")))
            o = pick(entries(day, "o"), venues.get(symbol, "?"), {"O"})
            c = pick(entries(day, "c"), venues.get(symbol, "?"), {"6"})
            if bar and o and c and float(bar["v"]) > 0:
                opens.append(100 * float(o.get("s") or 0) / float(bar["v"]))
                closes.append(100 * float(c.get("s") or 0) / float(bar["v"]))
        if opens:
            parts.append(
                f"{symbol} open {statistics.median(opens):.2f}% close "
                f"{statistics.median(closes):.2f}% of the day ({len(opens)} days)"
            )
    return "; ".join(parts) or "no day with both prints and a bar"


def us_symbols() -> tuple[list[str], dict[str, str]]:
    universe = Universe.load(get_settings().universe_file)
    mine = [s for s in universe.symbols if s.type in {"stock", "etf"} and calendar_for(s) == "nyse"]
    venues = {s.symbol: VENUE.get(s.exchange or "", "?") for s in mine}
    return [s.symbol for s in mine], venues


def statuses_summary(got: list[tuple[float, Frame]]) -> str:
    kinds = Counter(str(m.get("T")) for _, m in got)
    status = [(at, m) for at, m in got if m.get("T") == "s"]
    luld = [m for _, m in got if m.get("T") == "l"]
    parts = [f"messages {dict(kinds) or 'none'}"]
    if status:
        lags = sorted(lag_s(at, str(m["t"])) for at, m in status if m.get("t"))
        codes = Counter(f"{m.get('sc')}/{m.get('rc')}" for _, m in status)
        parts.append(
            f"{len(status)} statuses of {len({m.get('S') for _, m in status})} symbols, fields "
            f"{sorted(status[0][1])}, codes {dict(codes.most_common(12))}, lag median "
            f"{lags[len(lags) // 2] if lags else float('nan'):.1f} s; e.g. "
            + " | ".join(
                f"{m.get('S')} {m.get('sc')} {m.get('sm')} {m.get('rc')} {m.get('rm')} {m.get('t')}"
                for _, m in status[:4]
            )
        )
    if luld:
        parts.append(f"{len(luld)} LULD, fields {sorted(luld[0])}, e.g. {luld[0]}")
    return "; ".join(parts)


def listen_both(
    conns: list[tuple[ClientConnection, Tape]], seconds: float
) -> list[list[tuple[float, Frame]]]:
    """Every message of each connection over the next ``seconds``, read in turns."""
    got: list[list[tuple[float, Frame]]] = [[] for _ in conns]
    open_ = set(range(len(conns)))
    end = time.monotonic() + seconds
    while open_ and time.monotonic() < end:
        for i in sorted(open_):
            frames = receive(*conns[i], 0.2)
            if frames is None:  # closed: its note is on the tape
                open_.discard(i)
            got[i] += [(time.time(), m) for m in frames or []]
    return got


def stream(probe: Probe, symbols: list[str]) -> None:
    held: list[tuple[ClientConnection, Tape]] = []

    def connect(feed: str) -> str:
        tape = probe.tape(f"statuses-{feed}")
        ws = probe.open(feed, tape)
        held.append((ws, tape))
        return brief(probe.auth(ws, tape))

    def sub(i: int, frame: Frame) -> str:
        ws, tape = held[i]
        return brief(ask(ws, tape, frame))

    probe.step("6a iex auth", lambda: connect("iex"))
    if not held:
        return
    first = symbols[:STREAM_SYMBOLS]
    probe.step(
        f"6b iex {len(first)} trades", lambda: sub(0, {"action": "subscribe", "trades": first})
    )
    probe.step(
        f"6c iex statuses {len(symbols)}",
        lambda: sub(0, {"action": "subscribe", "statuses": symbols}),
    )
    probe.step("6d iex statuses *", lambda: sub(0, {"action": "subscribe", "statuses": ["*"]}))
    probe.step("6e iex lulds 3", lambda: sub(0, {"action": "subscribe", "lulds": symbols[:3]}))
    probe.step("7a delayed_sip auth", lambda: connect("delayed_sip"))
    if len(held) > 1:
        probe.step(
            "7b delayed_sip statuses *",
            lambda: sub(1, {"action": "subscribe", "statuses": ["*"], "lulds": symbols[:3]}),
        )
        got = listen_both(held, LISTEN_S)
        probe.step(f"7c iex {LISTEN_S:g} s", lambda: statuses_summary(got[0]))
        probe.step(f"7d delayed_sip {LISTEN_S:g} s", lambda: statuses_summary(got[1]))
    for ws, _ in held:
        ws.close()


def run(probe: Probe) -> None:
    symbols, venues = us_symbols()
    new_york = datetime.now(ZoneInfo("America/New_York"))
    probe.line("when", f"{new_york:%Y-%m-%d %H:%M:%S %A} New York")
    probe.line("symbols", f"{len(symbols)} US; venues {dict(Counter(venues.values()))}")
    with httpx2.Client(base_url=DATA, headers=probe.headers(), timeout=60.0) as client:
        rest = Rest(probe, client)
        probe.step("1b fields", lambda: fields(rest, probe))
        probe.step(f"1c codes {DAYS} days", lambda: tallies(rest))
        probe.step("2a depth (SPY, January)", lambda: depth(rest))
        probe.step("2b feed", lambda: feeds(rest))
        probe.step("3 paging", lambda: paging(rest, symbols))
        probe.step("4 official price", lambda: official(rest, probe, venues))
        probe.step("5 auction share", lambda: share(rest, venues))
    stream(probe, symbols)


def main() -> int:
    settings = get_settings()
    key, secret = settings.alpaca_api_key_id, settings.alpaca_api_secret_key
    if key is None or secret is None:
        print("The Alpaca keys are empty in .env: run scripts/alpaca-keys.ps1 first.")
        return 1
    probe = Probe(key.get_secret_value(), secret.get_secret_value(), REPORT)
    try:
        run(probe)
    finally:
        probe.save()
    print(f"\nSaved {REPORT} and the recordings in {RECORDINGS} (not committed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
