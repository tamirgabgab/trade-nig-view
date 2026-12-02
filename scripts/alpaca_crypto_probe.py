"""Probe and record Alpaca's crypto market data (E5 stage 1; CLAUDE.md section 10, ADR 0040).

Nothing about the crypto endpoints is taken from memory: this runs on the user's machine, from
``backend/``::

    uv run python ../scripts/alpaca_crypto_probe.py

and answers what E5 is built on, each on one line of ``data/alpaca-crypto-probe.txt``:

1. depth: the first 1Min, 1Hour and 1Day bar of each symbol since 2015;
2. the daily bar: where Alpaca's day starts (UTC), and Yahoo's daily series of the same days
   (its first date, its time zone, how far its closes are from Alpaca's);
3. a market that never closes: a Saturday's 1Min bars (1,440, or are quiet minutes missing?), its
   5Min and 1Hour bars, where 4Hour bars start;
4. bars ending now (is there a delay like the stocks' 15 minutes?), a page of 10,000 and its token;
5. the symbol's spelling (``BTC/USD``, ``BTCUSD``, ``BTC-USD``) and several symbols in one call;
6. quotes and trades: a minute of each (fields, the spread), how far back quotes go, the latest
   quotes, trades and bars, the snapshot and the order book;
7. the other locations (``us-1``, ``eu-1``), for the record;
8. the stream: the frames of a session, 20 s of trades, quotes and bars and how late they
   arrive, and whether it can stay open beside the stocks' ``iex`` stream;
9. with ``--more`` (only these, into ``data/alpaca-crypto-probe-more.txt``): what E5 would
   otherwise take from the stocks' code. The quote in force across midnight (``sort=desc``,
   ``limit=1``), pages of 10,000 quotes and trades, each symbol's first quote and trade, a
   10 s window at a midnight mark and at a quiet hour, and minutes without trades (``n=0``)
   against their quotes: what such a bar's prices are.

Bodies go to ``data/alpaca-recordings/crypto-*.json`` and the stream's frames to
``stream-crypto*.jsonl`` (never committed). Nothing is printed or saved if a key appears in it.
Market data only: the two data hosts, no trading or account endpoint.
"""

from __future__ import annotations

import math
import statistics
import sys
import time
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx2
import pandas as pd
from alpaca_stream_probe import (
    DATA,
    LISTEN_S,
    RECORDINGS,
    Frame,
    Probe,
    ask,
    brief,
    lag_s,
    listen,
)

from app.config import REPO_ROOT, get_settings
from app.data.providers import yahoo

REPORT = REPO_ROOT / "data" / "alpaca-crypto-probe.txt"
MORE = REPO_ROOT / "data" / "alpaca-crypto-probe-more.txt"
ROOT = "/v1beta3/crypto"
SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD"]
SINCE = "2015-01-01T00:00:00Z"
# A week with a weekend in it; 2026-11-21 is a Saturday.
WEEK = ("2026-11-20T00:00:00Z", "2026-11-26T23:59:59Z")
SATURDAY = ("2026-11-21T00:00:00Z", "2026-11-21T23:59:59Z")
MINUTE = ("2026-11-24T15:00:00Z", "2026-11-24T15:01:00Z")


def slug(symbol: str) -> str:
    return symbol.replace("/", "")


class Rest:
    """GETs under one location of the crypto data API; every body can be recorded."""

    def __init__(self, probe: Probe, client: httpx2.Client, loc: str = "us") -> None:
        self._probe, self._client, self._loc = probe, client, loc

    def get(self, path: str, record: str = "", **params: str | int) -> tuple[int, dict[str, Any]]:
        r = self._client.get(f"{ROOT}/{self._loc}/{path}", params=params)
        if record:
            self._probe.files[RECORDINGS / f"crypto-{record}.json"] = r.text
        if not r.is_success:
            return r.status_code, {"error": r.text[:200]}
        body: dict[str, Any] = r.json()
        body["_limit_header"] = r.headers.get("x-ratelimit-limit")
        return r.status_code, body

    def bars(
        self,
        symbol: str,
        timeframe: str,
        start: str,
        end: str = "",
        *,
        limit: int = 10000,
        record: str = "",
        token: str = "",
    ) -> tuple[int, list[Frame], dict[str, Any]]:
        params: dict[str, str | int] = {
            "symbols": symbol,
            "timeframe": timeframe,
            "start": start,
            "limit": limit,
        }
        if end:
            params["end"] = end
        if token:
            params["page_token"] = token
        code, body = self.get("bars", record, **params)
        found: dict[str, list[Frame]] = body.get("bars") or {}
        return code, found.get(symbol) or [], body


def failed(code: int, body: dict[str, Any]) -> str:
    return f"{code} {body.get('error')}"


def starts(bars: list[Frame], n: int = 8) -> str:
    return " ".join(str(b["t"])[11:16] for b in bars[:n])


def depth(rest: Rest, symbol: str) -> str:
    parts: list[str] = []
    for timeframe in ("1Min", "1Hour", "1Day"):
        code, bars, body = rest.bars(symbol, timeframe, SINCE, limit=1)
        parts.append(f"{timeframe} {bars[0]['t'] if bars else failed(code, body)}")
    return "first " + ", ".join(parts)


def daily(rest: Rest, symbol: str) -> str:
    code, bars, body = rest.bars(symbol, "1Day", *WEEK, record=f"bars-{slug(symbol)}-1Day")
    if not bars:
        return failed(code, body)
    days = " | ".join(f"{b['t']} o={b['o']} c={b['c']} v={b['v']}" for b in bars)
    return f"{len(bars)} bars, fields {sorted(bars[0])}: {days}"


def yahoo_daily(rest: Rest, symbol: str) -> str:
    """Yahoo's daily series of the same week against Alpaca's (Yahoo spells it ``BTC-USD``)."""
    ticker = symbol.replace("/", "-")
    # Private on purpose: only app.data.providers.yahoo imports yfinance (CLAUDE.md section 8).
    history = yahoo._yfinance_daily(ticker, date(2010, 1, 1), datetime.now(UTC).date())
    if history.empty:
        return f"Yahoo has no daily bars of {ticker}"
    index = pd.DatetimeIndex(history.index)
    closes = {str(t.date()): float(c) for t, c in zip(index, history["Close"], strict=True)}
    volumes = {str(t.date()): float(v) for t, v in zip(index, history["Volume"], strict=True)}
    _, bars, _ = rest.bars(symbol, "1Day", *WEEK)
    gaps: list[str] = []
    for b in bars:
        day = str(b["t"])[:10]
        if day in closes:
            # The volume's unit (coins or dollars) shows in the two numbers side by side.
            gaps.append(
                f"{day[5:]} {(closes[day] / float(b['c']) - 1) * 1e4:+.1f}bp "
                f"(volume Yahoo {volumes[day]:.6g}, Alpaca {float(b['v']):.6g})"
            )
    return (
        f"{ticker}: {len(history)} daily bars from {index[0].date()} to {index[-1].date()}, "
        f"index tz {index.tz}, first stamp {index[0]}, columns {list(history.columns)}; "
        f"Yahoo close against Alpaca's of the same date: {', '.join(gaps) or 'no common day'}"
    )


def day_from_minutes(rest: Rest, symbol: str) -> str:
    """Is Alpaca's daily bar the minutes of 00:00 to 23:59 UTC?"""
    _, days, _ = rest.bars(symbol, "1Day", *SATURDAY)
    code, minutes, body = rest.bars(symbol, "1Min", *SATURDAY)
    if not days or not minutes:
        return f"no bars ({failed(code, body)})"
    d = days[0]
    return (
        f"1Day t={d['t']} o={d['o']} h={d['h']} l={d['l']} c={d['c']} v={d['v']} | "
        f"its UTC day's minutes: o={minutes[0]['o']} h={max(float(m['h']) for m in minutes)} "
        f"l={min(float(m['l']) for m in minutes)} c={minutes[-1]['c']} "
        f"v={sum(float(m['v']) for m in minutes):.6f}"
    )


def saturday(rest: Rest, symbol: str) -> str:
    record = f"bars-{slug(symbol)}-1Min-saturday"
    code, bars, body = rest.bars(symbol, "1Min", *SATURDAY, record=record)
    if not bars:
        return failed(code, body)
    quiet = sum(1 for b in bars if float(b["v"]) == 0)
    token = "yes" if body.get("next_page_token") else "no"
    return (
        f"{len(bars)} of 1440 minutes (zero volume {quiet}), first {bars[0]['t']}, "
        f"last {bars[-1]['t']}, next-token {token}"
    )


def weekend_frames(rest: Rest, symbol: str) -> str:
    parts: list[str] = []
    for timeframe, name in (("5Min", "5Min"), ("1Hour", "1Hour"), ("4Hour", "4Hour")):
        record = f"bars-{slug(symbol)}-{name}-saturday"
        code, bars, body = rest.bars(symbol, timeframe, *SATURDAY, record=record)
        parts.append(
            f"{timeframe}: {len(bars)} bars, starts {starts(bars)}"
            if bars
            else f"{timeframe}: {failed(code, body)}"
        )
    return " | ".join(parts)


def now_bars(rest: Rest, symbol: str) -> str:
    start = (datetime.now(UTC) - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    code, bars, body = rest.bars(symbol, "1Min", start)
    if not bars:
        return failed(code, body)
    late = lag_s(time.time(), str(bars[-1]["t"]))
    return f"{len(bars)} bars in 30 minutes, the newest opened {late:.0f} s ago"


def page(rest: Rest, symbol: str) -> str:
    code, bars, body = rest.bars(symbol, "1Min", "2026-11-01T00:00:00Z", "2026-11-20T23:59:59Z")
    if not bars:
        return failed(code, body)
    token = str(body.get("next_page_token") or "")
    text = (
        f"{len(bars)} bars, first {bars[0]['t']}, last {bars[-1]['t']}, "
        f"next-token {'yes' if token else 'no'}, limit header {body.get('_limit_header')}"
    )
    if token:
        _, more, _ = rest.bars(
            symbol, "1Min", "2026-11-01T00:00:00Z", "2026-11-20T23:59:59Z", token=token
        )
        text += f" | next page: {len(more)} bars, first {more[0]['t'] if more else '-'}"
    return text


def spelling(rest: Rest, symbol: str) -> str:
    code, body = rest.get("bars", symbols=symbol, timeframe="1Day", start=WEEK[0], end=WEEK[1])
    found: dict[str, list[Frame]] = body.get("bars") or {}
    if code != 200:  # noqa: PLR2004
        return failed(code, body)
    return f"200, keys {sorted(found)}, bars {sum(len(v) for v in found.values())}"


def ticks(rest: Rest, kind: str, symbol: str, window: tuple[str, str], record: str = "") -> str:
    """A window of ``quotes`` or ``trades``."""
    code, body = rest.get(kind, record, symbols=symbol, start=window[0], end=window[1], limit=1000)
    found: dict[str, list[Frame]] = body.get(kind) or {}
    rows = found.get(symbol) or []
    if not rows:
        return failed(code, body) if code != 200 else "200, none"  # noqa: PLR2004
    text = f"{len(rows)} {kind}, fields {sorted(rows[0])}, first {rows[0]}"
    if kind == "quotes":
        spreads = [
            (float(q["ap"]) - float(q["bp"])) / ((float(q["ap"]) + float(q["bp"])) / 2) * 1e4
            for q in rows
            if float(q["bp"]) > 0 and float(q["ap"]) > 0
        ]
        if spreads:
            text += f" | spread median {statistics.median(spreads):.2f}bp, max {max(spreads):.2f}bp"
    return text


def latest(rest: Rest, path: str, record: str) -> str:
    code, body = rest.get(path, record, symbols=",".join(SYMBOLS))
    if code != 200:  # noqa: PLR2004
        return failed(code, body)
    top = [k for k in body if not k.startswith("_")]
    found: dict[str, Any] = body.get(top[0]) or {} if top else {}
    one: Any = found.get(SYMBOLS[0])
    fields = sorted(one) if isinstance(one, dict) else type(one).__name__
    shown = str(one)[:300]
    return f"top {top}, symbols {sorted(found)}, fields {fields}, {SYMBOLS[0]}: {shown}"


def stream_summary(got: list[tuple[float, Frame]]) -> str:
    kinds = Counter(str(m.get("T")) for _, m in got)
    parts = [f"messages {dict(kinds) or 'none'}"]
    for kind in ("t", "q", "b"):
        some = [(at, m) for at, m in got if m.get("T") == kind]
        if not some:
            continue
        lags = sorted(lag_s(at, str(m["t"])) for at, m in some)
        per_symbol = Counter(str(m.get("S")) for _, m in some)
        parts.append(
            f"{kind}: {dict(per_symbol)}, lag median {lags[len(lags) // 2]:.2f} s, "
            f"max {lags[-1]:.2f} s, fields {sorted(some[0][1])}, first {some[0][1]}"
        )
    return " | ".join(parts)


def stream(probe: Probe, loc: str = "us") -> str:
    tape = probe.tape("crypto" if loc == "us" else f"crypto-{loc}")
    ws = probe.open(f"v1beta3/crypto/{loc}", tape)
    try:
        auth = brief(probe.auth(ws, tape))
        subscribe = {"action": "subscribe", "trades": SYMBOLS, "quotes": SYMBOLS, "bars": SYMBOLS}
        sub = brief(ask(ws, tape, subscribe))
        # Bars arrive once a minute: listen long enough to see one.
        return f"auth {auth} | {sub} | {stream_summary(listen(ws, tape, 70.0))}"
    finally:
        ws.close()


def beside_stocks(probe: Probe) -> str:
    """Can the crypto stream stay open while the stocks' ``iex`` stream is (the app holds one)?"""
    tape = probe.tape("crypto-beside-iex")
    stocks = probe.open("iex", tape)
    try:
        first = brief(probe.auth(stocks, tape))
        crypto = probe.open("v1beta3/crypto/us", tape)
        try:
            second = brief(probe.auth(crypto, tape))
            sub = brief(ask(crypto, tape, {"action": "subscribe", "trades": SYMBOLS[:1]}))
            got = listen(crypto, tape, LISTEN_S)
        finally:
            crypto.close()
        still = brief(ask(stocks, tape, {"action": "subscribe", "trades": ["AAPL"]}))
    finally:
        stocks.close()
    return (
        f"iex auth {first} | crypto auth {second} | {sub} | {len(got)} messages in "
        f"{LISTEN_S:g} s | iex after it: {still}"
    )


def run(probe: Probe) -> None:
    probe.line("when", f"{datetime.now(UTC):%Y-%m-%d %H:%M:%S %A} UTC")
    with httpx2.Client(base_url=DATA, headers=probe.headers(), timeout=60.0) as client:
        rest = Rest(probe, client)
        btc, sol = SYMBOLS[0], SYMBOLS[2]
        for s in SYMBOLS:
            probe.step(f"1 depth {s}", lambda s=s: depth(rest, s))
        for s in SYMBOLS:
            probe.step(f"2a 1Day {s}", lambda s=s: daily(rest, s))
        for s in SYMBOLS:
            probe.step(f"2b Yahoo {s}", lambda s=s: yahoo_daily(rest, s))
        probe.step("2c day against minutes", lambda: day_from_minutes(rest, btc))
        for s in SYMBOLS:
            probe.step(f"3a Saturday 1Min {s}", lambda s=s: saturday(rest, s))
        probe.step("3b Saturday frames BTC", lambda: weekend_frames(rest, btc))
        probe.step("3c Saturday frames SOL", lambda: weekend_frames(rest, sol))
        probe.step("4a bars ending now", lambda: now_bars(rest, btc))
        probe.step("4b a page of 10,000", lambda: page(rest, btc))
        for spelled in ("BTC/USD", "BTCUSD", "BTC-USD", ",".join(SYMBOLS)):
            probe.step(f"5 symbols={spelled}"[:26], lambda x=spelled: spelling(rest, x))
        for s in (btc, sol):
            name = slug(s)
            probe.step(
                f"6a quotes, a minute {name}",
                lambda s=s, name=name: ticks(rest, "quotes", s, MINUTE, f"quotes-{name}"),
            )
            probe.step(
                f"6b trades, a minute {name}",
                lambda s=s, name=name: ticks(rest, "trades", s, MINUTE, f"trades-{name}"),
            )
        for year in (2025, 2023, 2021):
            window = (f"{year}-06-15T15:00:00Z", f"{year}-06-15T15:01:00Z")
            probe.step(f"6c quotes in {year}", lambda w=window: ticks(rest, "quotes", btc, w))
            probe.step(f"6d trades in {year}", lambda w=window: ticks(rest, "trades", btc, w))
        probe.step("6e latest quotes", lambda: latest(rest, "latest/quotes", "latest-quotes"))
        probe.step("6f latest trades", lambda: latest(rest, "latest/trades", "latest-trades"))
        probe.step("6g latest bars", lambda: latest(rest, "latest/bars", "latest-bars"))
        probe.step("6h snapshots", lambda: latest(rest, "snapshots", "snapshots"))
        probe.step("6i order books", lambda: latest(rest, "latest/orderbooks", ""))
        for loc in ("us-1", "eu-1"):
            probe.step(f"7 location {loc}", lambda loc=loc: depth(Rest(probe, client, loc), btc))
    probe.step("8a crypto stream, 70 s", lambda: stream(probe))
    time.sleep(2.0)  # let the server count the connection as closed
    probe.step("8b crypto beside iex", lambda: beside_stocks(probe))


# ---------------------------------------------------------------- 9: --more


def rows_of(body: dict[str, Any], kind: str, symbol: str) -> list[Frame]:
    found: dict[str, list[Frame]] = body.get(kind) or {}
    return found.get(symbol) or []


def stamp(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def before_midnight(rest: Rest, symbol: str) -> str:
    """The quote in force at today's 00:00 UTC: the last one of yesterday, newest first."""
    midnight = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    start = stamp(midnight - timedelta(days=1))
    end = (midnight - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%S") + ".999999999Z"
    code, body = rest.get("quotes", symbols=symbol, start=start, end=end, limit=1, sort="desc")
    rows = rows_of(body, "quotes", symbol)
    if code != 200:  # noqa: PLR2004
        return failed(code, body)
    token = "yes" if body.get("next_page_token") else "no"
    return f"{len(rows)} row(s), next-token {token}: {rows[0] if rows else '-'}"


def big_page(rest: Rest, kind: str, symbol: str, hours: int) -> str:
    """One page of ``limit=10000`` over ``hours`` hours ending an hour ago."""
    end = datetime.now(UTC) - timedelta(hours=1)
    start = end - timedelta(hours=hours)
    code, body = rest.get(kind, symbols=symbol, start=stamp(start), end=stamp(end), limit=10000)
    rows = rows_of(body, kind, symbol)
    if code != 200:  # noqa: PLR2004
        return failed(code, body)
    token = str(body.get("next_page_token") or "")
    text = f"{len(rows)} {kind} in {hours} h, next-token {'yes' if token else 'no'}"
    if rows:
        text += f", first {rows[0]['t']}, last {rows[-1]['t']}"
    if token:
        params: dict[str, str | int] = {
            "symbols": symbol,
            "start": stamp(start),
            "end": stamp(end),
            "limit": 10000,
            "page_token": token,
        }
        _, more = rest.get(kind, **params)
        text += f" | next page: {len(rows_of(more, kind, symbol))}"
    return text


def first_rows(rest: Rest, symbol: str) -> str:
    parts: list[str] = []
    for kind in ("quotes", "trades"):
        code, body = rest.get(kind, symbols=symbol, start=SINCE, limit=1)
        rows = rows_of(body, kind, symbol)
        parts.append(f"first {kind[:-1]} {rows[0]['t'] if rows else failed(code, body)}")
    return ", ".join(parts)


def mark(rest: Rest, symbol: str, at: datetime) -> str:
    """The quotes of the 10 s from ``at`` (a spread sample) and the one in force before it."""
    end = (at + timedelta(seconds=9)).strftime("%Y-%m-%dT%H:%M:%S") + ".999999999Z"
    code, body = rest.get("quotes", symbols=symbol, start=stamp(at), end=end, limit=10000)
    if code != 200:  # noqa: PLR2004
        return failed(code, body)
    rows = rows_of(body, "quotes", symbol)
    start = stamp(at - timedelta(days=1))
    last = (at - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%S") + ".999999999Z"
    _, prior = rest.get("quotes", symbols=symbol, start=start, end=last, limit=1, sort="desc")
    held = rows_of(prior, "quotes", symbol)
    age = lag_s(at.timestamp(), str(held[0]["t"])) if held else math.nan
    return f"{len(rows)} quotes in 10 s; the one in force before it is {age:.1f} s old"


def mid(q: Frame) -> float:
    return (float(q["bp"]) + float(q["ap"])) / 2


def quiet_minutes(rest: Rest, symbol: str) -> str:
    """Minutes of the last hour without trades (``n=0``) against their quotes: is the bar's
    open the first quote's midpoint, its close the last one's, its range theirs?"""
    end = datetime.now(UTC).replace(second=0, microsecond=0) - timedelta(minutes=5)
    start = end - timedelta(hours=1)
    _, bars, _ = rest.bars(symbol, "1Min", stamp(start), stamp(end))
    quiet = [b for b in bars if int(b.get("n") or 0) == 0][:3]
    busy = [b for b in bars if int(b.get("n") or 0) > 0][:1]
    if not quiet:
        return f"{len(bars)} minutes, none without trades"
    parts = [f"{len(bars)} minutes, {sum(int(b.get('n') or 0) == 0 for b in bars)} with n=0"]
    for b in quiet + busy:
        t0 = datetime.fromisoformat(str(b["t"]).replace("Z", "+00:00"))
        last = (t0 + timedelta(seconds=59)).strftime("%Y-%m-%dT%H:%M:%S") + ".999999999Z"
        _, body = rest.get("quotes", symbols=symbol, start=stamp(t0), end=last, limit=10000)
        q = [r for r in rows_of(body, "quotes", symbol) if float(r["bp"]) > 0]
        mids = [mid(r) for r in q]
        text = f"{str(b['t'])[11:16]} n={b['n']} o={b['o']} h={b['h']} l={b['l']} c={b['c']}"
        if mids:
            text += (
                f" | {len(q)} quotes: first mid {mids[0]:.6g}, last {mids[-1]:.6g}, "
                f"max {max(mids):.6g}, min {min(mids):.6g}, "
                f"max ask {max(float(r['ap']) for r in q):.6g}, "
                f"min bid {min(float(r['bp']) for r in q):.6g}"
            )
        parts.append(text)
    return " | ".join(parts)


def more(probe: Probe) -> None:
    probe.line("when", f"{datetime.now(UTC):%Y-%m-%d %H:%M:%S %A} UTC")
    yesterday = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=1
    )
    with httpx2.Client(base_url=DATA, headers=probe.headers(), timeout=60.0) as client:
        rest = Rest(probe, client)
        for s in SYMBOLS:
            probe.step(f"9a in force at 00:00 {slug(s)}", lambda s=s: before_midnight(rest, s))
        probe.step("9b quotes page BTCUSD", lambda: big_page(rest, "quotes", SYMBOLS[0], 1))
        probe.step("9c trades page BTCUSD", lambda: big_page(rest, "trades", SYMBOLS[0], 24))
        for s in SYMBOLS:
            probe.step(f"9d first rows {slug(s)}", lambda s=s: first_rows(rest, s))
        for s in SYMBOLS:
            for hour in (0, 3, 15):
                at = yesterday + timedelta(hours=hour)
                probe.step(f"9e mark {hour:02d}:00 {slug(s)}", lambda s=s, at=at: mark(rest, s, at))
        for s in SYMBOLS:
            probe.step(f"9f n=0 minutes {slug(s)}", lambda s=s: quiet_minutes(rest, s))


def main() -> int:
    settings = get_settings()
    key, secret = settings.alpaca_api_key_id, settings.alpaca_api_secret_key
    if key is None or secret is None:
        print("The Alpaca keys are empty in .env: run scripts/alpaca-keys.ps1 first.")
        return 1
    extra = "--more" in sys.argv[1:]
    report = MORE if extra else REPORT
    probe = Probe(key.get_secret_value(), secret.get_secret_value(), report)
    try:
        (more if extra else run)(probe)
    finally:
        probe.save()
    print(f"\nSaved {report} and {RECORDINGS / 'crypto-*.json'} (not committed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
