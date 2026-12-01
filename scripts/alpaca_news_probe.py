"""Probe Alpaca's news (E9; CLAUDE.md section 10, ADR 0040).

Runs on the user's machine (the data host is not reachable from the cloud), from ``backend/``::

    uv run python ../scripts/alpaca_news_probe.py

Any hour. Each answer is one line of ``data/alpaca-news-probe.txt``:

1. the path, a headline's fields and its time stamps, the rate-limit headers;
2. the largest page (``limit``) the endpoint takes;
3. how far back the headlines go: the earliest of AAPL and SPY, and AAPL's count per month in
   2015 to 2017 (a gap in 2016 is reported on Alpaca's forum);
4. how many headlines a day: the universe's US symbols over 60 days (median and max per symbol,
   and the headlines of the whole list a day, each counted once);
5. paging: a year of every US symbol in one request chain (headlines, pages, seconds), and
   whether a headline naming several symbols comes back once;
6. updates: how many headlines were updated after they were created, and by how long.

Response bodies go to ``data/alpaca-recordings/news-*.json`` (never committed: the text is
Benzinga's). Market data only: the data host, no trading or account endpoint.
"""

from __future__ import annotations

import statistics
import sys
import time
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx2
from alpaca_stream_probe import DATA, RECORDINGS, Probe

from app.config import REPO_ROOT, get_settings
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe

REPORT = REPO_ROOT / "data" / "alpaca-news-probe.txt"
PATH = "/v1beta1/news"
DAYS = 60
OK = 200

Item = dict[str, Any]


def us_symbols() -> list[str]:
    """The universe's US stocks and ETFs (what the news names)."""
    universe = Universe.load(get_settings().universe_file)
    return [
        s.symbol
        for s in universe.symbols
        if s.type in {"stock", "etf"} and calendar_for(s) == "nyse"
    ]


def stamp(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


class Rest:
    def __init__(self, probe: Probe, client: httpx2.Client) -> None:
        self._probe, self._client = probe, client

    def page(self, record: str = "", **params: str) -> httpx2.Response:
        r = self._client.get(PATH, params=params)
        if record:
            self._probe.files[RECORDINGS / f"news-{record}.json"] = r.text
        return r

    def chain(self, symbols: list[str], start: str, end: str, limit: str) -> tuple[list[Item], int]:
        """Every headline from ``start`` to ``end`` (newest first) and the pages it took."""
        params = {"symbols": ",".join(symbols), "start": start, "end": end, "limit": limit}
        params["sort"] = "desc"
        found: list[Item] = []
        pages = 0
        while True:
            r = self.page(**params)
            pages += 1
            if r.status_code != OK:
                raise RuntimeError(f"{r.status_code} {r.text[:200]}")
            body: dict[str, Any] = r.json()
            found.extend(body.get("news") or [])
            token = body.get("next_page_token")
            if not token:
                return found, pages
            params["page_token"] = str(token)


def fields(rest: Rest) -> str:
    r = rest.page("sample", symbols="AAPL", limit="5")
    if r.status_code != OK:
        return f"{r.status_code} {r.text[:200]}"
    news: list[Item] = r.json().get("news") or []
    limits = {k: v for k, v in r.headers.items() if k.lower().startswith("x-ratelimit")}
    first = news[0] if news else {}
    shown = {k: first.get(k) for k in ("id", "created_at", "updated_at", "source", "symbols")}
    return (
        f"GET {PATH} -> 200; top keys {sorted(r.json())}; headline keys {sorted(first)}; "
        f"first {shown}; headline {str(first.get('headline'))[:80]!r}; "
        f"content empty {not first.get('content')}; rate limit {limits}"
    )


def largest_page(rest: Rest) -> str:
    answers: list[str] = []
    for limit in ("50", "51", "100", "1000"):
        r = rest.page(symbols="AAPL,MSFT,SPY", limit=limit)
        got = len(r.json().get("news") or []) if r.status_code == OK else None
        answers.append(f"limit {limit} -> {r.status_code}, {got} headlines")
    return "; ".join(answers)


def depth(rest: Rest) -> str:
    parts: list[str] = []
    for symbol in ("AAPL", "SPY"):
        r = rest.page(symbols=symbol, start="2010-01-01T00:00:00Z", sort="asc", limit="1")
        news: list[Item] = r.json().get("news") or [] if r.status_code == OK else []
        parts.append(f"{symbol} earliest {news[0]['created_at'] if news else r.status_code}")
    months: list[str] = []
    for year in (2015, 2016, 2017):
        for month in range(1, 13):
            start = date(year, month, 1)
            end = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
            found, _ = rest.chain(["AAPL"], f"{start}T00:00:00Z", f"{end}T23:59:59Z", "50")
            months.append(f"{year}-{month:02d}:{len(found)}")
    return "; ".join(parts) + "; AAPL per month " + " ".join(months)


def per_day(rest: Rest, symbols: list[str]) -> str:
    end = datetime.now(UTC).date()
    start = end - timedelta(days=DAYS)
    began = time.monotonic()
    found, pages = rest.chain(symbols, f"{start}T00:00:00Z", f"{end}T23:59:59Z", "50")
    seconds = time.monotonic() - began
    mine = set(symbols)
    days: Counter[str] = Counter(stamp(n["created_at"]).date().isoformat() for n in found)
    by_symbol: dict[str, Counter[str]] = {s: Counter() for s in symbols}
    for n in found:
        day = stamp(n["created_at"]).date().isoformat()
        for s in set(n.get("symbols") or []) & mine:
            by_symbol[s][day] += 1
    total = {s: sum(c.values()) for s, c in by_symbol.items()}
    busiest = sorted(total, key=lambda s: -total[s])[:8]
    quiet = [s for s in symbols if total[s] == 0]
    per_symbol = ", ".join(
        f"{s} median {statistics.median([by_symbol[s][d] for d in days] or [0]):g} "
        f"max {max(by_symbol[s].values(), default=0)}"
        for s in busiest
    )
    a_day = list(days.values()) or [0]
    return (
        f"{len(found)} headlines in {pages} pages ({seconds:.1f} s) over {DAYS} days; "
        f"a day: median {statistics.median(a_day):g}, max {max(a_day)}; "
        f"busiest {per_symbol}; none: {quiet or '-'}"
    )


def paging(rest: Rest, symbols: list[str]) -> str:
    year = datetime.now(UTC).year - 1
    began = time.monotonic()
    found, pages = rest.chain(symbols, f"{year}-01-01T00:00:00Z", f"{year}-12-31T23:59:59Z", "50")
    seconds = time.monotonic() - began
    ids = Counter(n.get("id") for n in found)
    several = sum(1 for n in found if len(set(n.get("symbols") or []) & set(symbols)) > 1)
    size = sum(len(str(n.get("headline") or "")) + len(str(n.get("url") or "")) for n in found)
    return (
        f"{year}: {len(found)} headlines, {pages} pages, {seconds:.1f} s; repeated ids "
        f"{sum(1 for c in ids.values() if c > 1)}; naming several of the list {several}; "
        f"headline+url {size / max(len(found), 1):.0f} chars each"
    )


def updates(rest: Rest, symbols: list[str]) -> str:
    end = datetime.now(UTC).date()
    found, _ = rest.chain(
        symbols, f"{end - timedelta(days=DAYS)}T00:00:00Z", f"{end}T23:59:59Z", "50"
    )
    late = [
        (stamp(n["updated_at"]) - stamp(n["created_at"])).total_seconds()
        for n in found
        if n.get("updated_at") and n["updated_at"] != n["created_at"]
    ]
    if not late:
        return f"0 of {len(found)} updated after they were created"
    return (
        f"{len(late)} of {len(found)} updated after they were created; delay median "
        f"{statistics.median(late) / 60:.1f} min, max {max(late) / 3600:.1f} h"
    )


def run(probe: Probe) -> None:
    symbols = us_symbols()
    probe.line("when", f"{datetime.now(UTC):%Y-%m-%d %H:%M:%S} UTC")
    probe.line("symbols", f"{len(symbols)} US stocks and ETFs")
    with httpx2.Client(base_url=DATA, headers=probe.headers(), timeout=60.0) as client:
        rest = Rest(probe, client)
        probe.step("1 fields", lambda: fields(rest))
        probe.step("2 largest page", lambda: largest_page(rest))
        probe.step("3 depth", lambda: depth(rest))
        probe.step(f"4 per day ({DAYS} days)", lambda: per_day(rest, symbols))
        probe.step("5 paging (a year)", lambda: paging(rest, symbols))
        probe.step("6 updates", lambda: updates(rest, symbols))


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
