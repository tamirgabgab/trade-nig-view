"""Probe and record Alpaca's market-data stream (A3 stage 1; CLAUDE.md section 10, ADR 0040).

The stream is not reachable from the cloud, so this runs on the user's machine, from ``backend/``::

    uv run python ../scripts/alpaca_stream_probe.py

It answers what A3 is built on, each on one line of ``data/alpaca-stream-probe.txt``:

1. the ``websockets`` library completes a real handshake here (Windows Smart App Control);
2. the test stream (``v2/test``, FAKEPACA, around the clock): the frames of a session;
3. what a wrong key gets;
4. ``iex``: 30 symbols, what the 31st gets, 20 s of trades and how late they arrive;
5. a second connection while the first is open, on ``iex`` and on ``delayed_sip``;
6. ``delayed_sip`` alone (does Basic stream it, and how late), and what ``sip`` answers;
7. REST: the multi-symbol snapshot of every US symbol of the universe on ``iex`` and on
   ``delayed_sip``, and ``iex`` minute bars ending now.

Every frame goes to ``data/alpaca-recordings/stream-*.jsonl`` (never committed: the repository is
public and the data is the exchanges'). The keys travel in the auth frame's body: that frame is
saved without them, and nothing is printed or saved if a key appears in it. Market data only: the
two data hosts, no trading or account endpoint.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx2
import numpy as np
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import ClientConnection, connect

from app.config import REPO_ROOT, get_settings
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe

STREAM = "wss://stream.data.alpaca.markets"
DATA = "https://data.alpaca.markets"
RECORDINGS = REPO_ROOT / "data" / "alpaca-recordings"
REPORT = REPO_ROOT / "data" / "alpaca-stream-probe.txt"
STREAM_SYMBOLS = 30  # Basic's cap, to be confirmed here
LISTEN_S = 20.0
REPLY_S = 10.0
# Liquid and thin names that fill the list past the cap when the universe has fewer.
FILL = [
    "BRK.B",
    "JPM",
    "V",
    "MA",
    "JNJ",
    "WMT",
    "PG",
    "XOM",
    "CVX",
    "KO",
    "PEP",
    "DIS",
    "INTC",
    "CSCO",
    "ORCL",
    "CRM",
    "ADBE",
    "BAC",
    "HD",
    "COST",
    "MRK",
    "UNH",
    "LLY",
    "ABBV",
    "T",
    "VZ",
]
CONTROL = frozenset({"success", "error", "subscription"})

Frame = dict[str, Any]


class Tape:
    """One recording: every frame sent and received, the auth frame without its keys."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.lines: list[Frame] = []

    def sent(self, frame: Frame) -> None:
        shown = {**frame, "key": "<key>", "secret": "<secret>"} if "key" in frame else frame
        self.lines.append({"at": time.time(), "sent": shown})

    def received(self, raw: str | bytes) -> list[Frame]:
        if isinstance(raw, bytes):  # msgpack was not asked for: note it, do not guess
            self.lines.append({"at": time.time(), "binary_bytes": len(raw)})
            return []
        frames: list[Frame] = json.loads(raw)
        self.lines.append({"at": time.time(), "received": frames})
        return frames

    def note(self, text: str) -> None:
        self.lines.append({"at": time.time(), "note": text})


class Probe:
    def __init__(self, key: str, secret: str, report: Path = REPORT) -> None:
        self._key, self._secret, self._report = key, secret, report
        self.report: list[str] = []
        self.tapes: list[Tape] = []
        self.files: dict[Path, str] = {}  # REST bodies, saved with the tapes

    def line(self, label: str, text: str) -> None:
        text = text.replace(self._key, "<key>").replace(self._secret, "<secret>")
        self.report.append(f"{label:<26} {text}")
        print(self.report[-1], flush=True)

    def headers(self) -> dict[str, str]:
        return {"APCA-API-KEY-ID": self._key, "APCA-API-SECRET-KEY": self._secret}

    def step(self, label: str, run: Callable[[], str]) -> None:
        """One report line; an error is that line's answer, and the probe goes on."""
        try:
            self.line(label, run())
        except Exception as exc:  # whatever fails is the finding
            self.line(label, f"ERROR {type(exc).__name__}: {exc}")

    def tape(self, name: str) -> Tape:
        self.tapes.append(Tape(name))
        return self.tapes[-1]

    def open(self, feed: str, tape: Tape) -> ClientConnection:
        """Connect to ``feed`` (``v2/`` unless it names its own version) and read the welcome
        frame."""
        path = feed if "/" in feed else f"v2/{feed}"
        # legacy: the connection itself, kept open across steps (not a `with` block).
        ws = connect(f"{STREAM}/{path}", open_timeout=15, legacy=True)
        tape.note(f"connected to {path}")
        tape.note(f"welcome: {brief(receive(ws, tape, REPLY_S) or [])}")
        return ws

    def auth(self, ws: ClientConnection, tape: Tape, *, wrong: bool = False) -> list[Frame]:
        key, secret = ("wrong", "wrong") if wrong else (self._key, self._secret)
        return ask(ws, tape, {"action": "auth", "key": key, "secret": secret})

    def save(self) -> None:
        """Write the recordings and the report, unless a key shows in any of them."""
        texts = dict(self.files)
        for t in self.tapes:
            lines = "\n".join(json.dumps(x) for x in t.lines)
            texts[RECORDINGS / f"stream-{t.name}.jsonl"] = lines + "\n"
        texts[self._report] = "\n".join(self.report) + "\n"
        for text in texts.values():
            if self._key in text or self._secret in text:
                raise SystemExit("An Alpaca key appeared in the output: nothing was saved.")
        RECORDINGS.mkdir(parents=True, exist_ok=True)
        for path, text in texts.items():
            path.write_text(text, encoding="utf-8")


def receive(ws: ClientConnection, tape: Tape, wait_s: float) -> list[Frame] | None:
    """The next frame's messages: empty when none comes in ``wait_s``, None once closed."""
    try:
        return tape.received(ws.recv(timeout=wait_s))
    except TimeoutError:
        tape.note(f"nothing in {wait_s:g} s")
        return []
    except ConnectionClosed as exc:
        tape.note(f"closed: {exc}")
        return None


def ask(ws: ClientConnection, tape: Tape, frame: Frame) -> list[Frame]:
    """Send ``frame`` and return the answer's control messages (data may arrive before it)."""
    tape.sent(frame)
    ws.send(json.dumps(frame))
    end = time.monotonic() + REPLY_S
    while (left := end - time.monotonic()) > 0:
        frames = receive(ws, tape, left)
        if frames is None:
            break
        if control := [m for m in frames if m.get("T") in CONTROL]:
            return control
    return []


def listen(ws: ClientConnection, tape: Tape, seconds: float) -> list[tuple[float, Frame]]:
    """Every message of the next ``seconds``, with the time it arrived."""
    end = time.monotonic() + seconds
    got: list[tuple[float, Frame]] = []
    while (left := end - time.monotonic()) > 0:
        frames = receive(ws, tape, left)
        if frames is None:
            break
        got += [(time.time(), m) for m in frames]
    return got


def brief(frames: list[Frame]) -> str:
    """Control frames on one line: ``success: authenticated`` or ``error 406: ...``."""
    if not frames:
        return "no answer"
    parts: list[str] = []
    for f in frames:
        if f.get("T") == "error":
            parts.append(f"error {f.get('code')}: {f.get('msg')}")
        elif f.get("T") == "subscription":
            parts.append(
                "subscribed " + ", ".join(f"{len(v)} {k}" for k, v in f.items() if v and k != "T")
            )
        else:
            parts.append(f"{f.get('T')}: {f.get('msg')}")
    return "; ".join(parts)


def lag_s(arrived: float, stamp: str) -> float:
    """Seconds between a message's own time ("2026-11-24T15:00:00.005760953Z") and its arrival."""
    return arrived - int(np.datetime64(stamp.rstrip("Z"), "ns").astype(np.int64)) / 1e9


def trades_summary(got: list[tuple[float, Frame]], asked: list[str]) -> str:
    trades = [(at, m) for at, m in got if m.get("T") == "t"]
    kinds = Counter(str(m.get("T")) for _, m in got)
    if not trades:
        return f"no trades (messages: {dict(kinds) or 'none'}); is the market open?"
    lags = sorted(lag_s(at, str(m["t"])) for at, m in trades)
    per_symbol = Counter(str(m["S"]) for _, m in trades)
    conditions = Counter(c for _, m in trades for c in m.get("c") or [""])
    venues = Counter(str(m.get("x")) for _, m in trades)
    silent = [s for s in asked if s not in per_symbol]
    return (
        f"{len(trades)} trades of {len(per_symbol)} symbols (busiest {per_symbol.most_common(3)}, "
        f"silent {silent}), "
        f"lag median {lags[len(lags) // 2]:.2f} s, max {lags[-1]:.2f} s; "
        f"conditions {dict(conditions.most_common(8))}; venues {dict(venues)}; "
        f"messages {dict(kinds)}; fields {sorted(trades[0][1])}"
    )


def us_symbols() -> list[str]:
    """The universe's US stocks and ETFs, in the watchlist's order (what Alpaca serves), filled
    up to one past the stream's cap."""
    universe = Universe.load(get_settings().universe_file)
    mine = [
        s.symbol
        for s in universe.symbols
        if s.type in {"stock", "etf"} and calendar_for(s) == "nyse"
    ]
    more = [s for s in FILL if s not in mine]
    return mine + more[: max(0, STREAM_SYMBOLS + 1 - len(mine))]


def library() -> str:
    try:
        from websockets import speedups  # noqa: F401, PLC0415 - the native module, if it loads

        native = "native speedups loaded"
    except ImportError as exc:
        native = f"pure Python (the native module did not load: {exc})"
    return f"websockets {version('websockets')}, {native}, Python {sys.version.split()[0]}"


def test_stream(probe: Probe) -> str:
    tape = probe.tape("test")
    ws = probe.open("test", tape)
    try:
        auth = brief(probe.auth(ws, tape))
        fake = ["FAKEPACA"]
        subscribe = {"action": "subscribe", "trades": fake, "quotes": fake, "bars": fake}
        sub = brief(ask(ws, tape, subscribe))
        kinds = Counter(str(m.get("T")) for _, m in listen(ws, tape, 10.0))
    finally:
        ws.close()
    return f"{tape.lines[2]['note']} | auth {auth} | {sub} | 10 s: {dict(kinds)}"


def auth_only(probe: Probe, feed: str, name: str, *, wrong: bool = False) -> str:
    """What a new connection to ``feed`` is told when it authenticates."""
    tape = probe.tape(name)
    ws = probe.open(feed, tape)
    try:
        return brief(probe.auth(ws, tape, wrong=wrong))
    finally:
        ws.close()


def iex(probe: Probe, symbols: list[str]) -> None:
    tape = probe.tape("iex")
    held: list[ClientConnection] = []

    def auth() -> str:
        held.append(probe.open("iex", tape))
        return brief(probe.auth(held[0], tape))

    probe.step("4a iex auth", auth)
    if not held:
        return
    ws = held[0]
    first, extra = symbols[:STREAM_SYMBOLS], symbols[STREAM_SYMBOLS : STREAM_SYMBOLS + 1]

    def subscribe(some: list[str]) -> str:
        return brief(ask(ws, tape, {"action": "subscribe", "trades": some}))

    probe.step(f"4b iex {len(first)} symbols", lambda: subscribe(first))
    if extra:
        probe.step("4c iex one more symbol", lambda: subscribe(extra))
    probe.step(f"4d iex {LISTEN_S:g} s", lambda: trades_summary(listen(ws, tape, LISTEN_S), first))
    probe.step("5a second iex", lambda: auth_only(probe, "iex", "second-iex"))
    probe.step(
        "5b delayed_sip beside iex",
        lambda: auth_only(probe, "delayed_sip", "second-delayed_sip"),
    )
    # Still alive? A second connection may close the first.
    probe.step("5c first iex after them", lambda: subscribe(first[:1]))
    ws.close()
    time.sleep(2.0)  # let the server count the connection as closed


def delayed_sip(probe: Probe, symbols: list[str]) -> str:
    tape = probe.tape("delayed_sip")
    ws = probe.open("delayed_sip", tape)
    try:
        auth = brief(probe.auth(ws, tape))
        sub = brief(ask(ws, tape, {"action": "subscribe", "trades": symbols[:3]}))
        return f"auth {auth} | {sub} | {trades_summary(listen(ws, tape, LISTEN_S), symbols[:3])}"
    finally:
        ws.close()


def snapshot(probe: Probe, client: httpx2.Client, symbols: list[str], feed: str) -> str:
    r = client.get("/v2/stocks/snapshots", params={"symbols": ",".join(symbols), "feed": feed})
    if not r.is_success:
        return f"{r.status_code} {r.text[:200]}"
    probe.files[RECORDINGS / f"snapshots-{feed}.json"] = r.text
    body: dict[str, Any] = r.json()
    found: dict[str, Any] = body.get("snapshots", body)
    missing = [s for s in symbols if not found.get(s)]
    one: dict[str, Any] = found.get(symbols[0]) or {}
    trade: dict[str, Any] = one.get("latestTrade") or {}
    late = lag_s(time.time(), str(trade["t"])) if trade.get("t") else float("nan")
    return (
        f"{len(symbols) - len(missing)} of {len(symbols)} symbols in one call, "
        f"missing {missing}; {symbols[0]} last trade {trade.get('p')} {late:.0f} s ago; "
        f"fields {sorted(one)}; limit header {r.headers.get('x-ratelimit-limit')}"
    )


def iex_bars(probe: Probe, client: httpx2.Client, symbol: str) -> str:
    start = f"{np.datetime64(int(time.time()) - 20 * 60, 's')}Z"
    params = {"timeframe": "1Min", "feed": "iex", "start": start, "limit": "1000"}
    r = client.get(f"/v2/stocks/{symbol}/bars", params=params)
    if not r.is_success:
        return f"{r.status_code} {r.text[:200]}"
    probe.files[RECORDINGS / "bars-iex-now.json"] = r.text
    bars: list[Frame] = r.json().get("bars") or []
    if not bars:
        return "200, no bars; is the market open?"
    late = lag_s(time.time(), str(bars[-1]["t"]))
    return f"{len(bars)} bars of {symbol} in 20 minutes, the newest opened {late:.0f} s ago"


def run(probe: Probe) -> None:
    symbols = us_symbols()
    new_york = datetime.now(ZoneInfo("America/New_York"))
    probe.line("when", f"{new_york:%Y-%m-%d %H:%M:%S %A} New York")
    probe.step("1 library", library)
    probe.step("2 test stream", lambda: test_stream(probe))
    probe.step("3 wrong key (test)", lambda: auth_only(probe, "test", "errors", wrong=True))
    iex(probe, symbols)
    probe.step("6a delayed_sip alone", lambda: delayed_sip(probe, symbols))
    time.sleep(2.0)
    probe.step("6b sip auth", lambda: auth_only(probe, "sip", "sip"))
    with httpx2.Client(base_url=DATA, headers=probe.headers(), timeout=30.0) as client:
        probe.step("7a snapshots iex", lambda: snapshot(probe, client, symbols, "iex"))
        probe.step(
            "7b snapshots delayed_sip", lambda: snapshot(probe, client, symbols, "delayed_sip")
        )
        probe.step("7c iex bars ending now", lambda: iex_bars(probe, client, symbols[0]))


def main() -> int:
    settings = get_settings()
    key, secret = settings.alpaca_api_key_id, settings.alpaca_api_secret_key
    if key is None or secret is None:
        print("The Alpaca keys are empty in .env: run scripts/alpaca-keys.ps1 first.")
        return 1
    probe = Probe(key.get_secret_value(), secret.get_secret_value())
    try:
        run(probe)
    finally:
        probe.save()
    print(f"\nSaved {REPORT} and {RECORDINGS / 'stream-*.jsonl'} (not committed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
