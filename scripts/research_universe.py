"""Refresh the research universe's membership files (QB4, ADR 0148): ``backend/config/research``.

Run on the user's machine from ``backend/`` (network; never in the tests)::

    uv run python ../scripts/research_universe.py

1. Downloads ``fja05680/sp500`` (MIT; built from Wikipedia, CC BY-SA): the daily membership
   snapshots and today's list with GICS sectors and CIKs.
2. Writes ``sp500_members.csv`` (one row per stay in the index since 2016, ``last`` empty: still
   in it) and ``sp500_current.csv``.
3. With Alpaca keys in ``.env``: asks Alpaca's corporate actions (market data only) for the
   ``name_changes`` of every past member and writes ``renames.csv``, so a renamed company is one
   research symbol. Without keys the old ``renames.csv`` stays. The keys are never printed.

4. Writes ``nasdaq100_current.csv`` (MX7), today's Nasdaq-100, from Wikipedia's list of its companies.
   A page that cannot be read keeps the old file.

Review the diff, then commit the files (``git add backend/config/research``).
"""

from __future__ import annotations

import csv
import html
import io
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from pathlib import Path

from app.config import get_settings
from app.data.providers.alpaca import AlpacaProvider
from app.data.providers.base import ProviderError
from app.models.symbols import SymbolInfo

SOURCE = "https://raw.githubusercontent.com/fja05680/sp500/master/"
HISTORY = "S%26P%20500%20Historical%20Components%20%26%20Changes%20(Updated).csv"
CURRENT = "sp500.csv"
SINCE = date(2016, 1, 1)
FOLDER = Path(__file__).resolve().parents[1] / "backend" / "config" / "research"
NOTE = "From fja05680/sp500 (MIT), built from Wikipedia (CC BY-SA)."

NASDAQ = "https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies"
#: Fewer rows than this are not the index: the page has changed.
LEAST_NASDAQ = 90

Stay = tuple[str, date, date | None]


def yahoo(ticker: str) -> str:
    return ticker.strip().replace(".", "-")


def stays(snapshots: Iterable[tuple[date, set[str]]], since: date) -> tuple[list[Stay], date]:
    """Every stay in the index from ``since`` and the last snapshot's day. The snapshot in force
    on ``since`` (the last one dated on or before it) opens the window; a ticker missing from a
    snapshot left the day before it."""
    ordered = sorted(snapshots, key=lambda s: s[0])
    start = max((i for i, (day, _) in enumerate(ordered) if day <= since), default=0)
    found: list[Stay] = []
    open_: dict[str, date] = {}
    for day, tickers in ordered[start:]:
        gone = sorted(open_.keys() - tickers)
        found += [(ticker, open_.pop(ticker), day - timedelta(days=1)) for ticker in gone]
        for ticker in tickers - open_.keys():
            open_[ticker] = max(day, since)
    found += [(ticker, first, None) for ticker, first in open_.items()]
    return sorted(found, key=lambda s: (s[0], s[1])), ordered[-1][0]


def download(name: str) -> str:
    with urllib.request.urlopen(SOURCE + name, timeout=60) as answer:  # noqa: S310 (fixed https)
        return answer.read().decode("utf-8")


def nasdaq_page() -> str:
    # Wikipedia refuses a client that does not name itself.
    ask = urllib.request.Request(  # noqa: S310 (fixed https)
        NASDAQ, headers={"User-Agent": "index-members-reader/1.0 (reads one page, by hand)"}
    )
    with urllib.request.urlopen(ask, timeout=60) as answer:  # noqa: S310
        return answer.read().decode("utf-8")


def nasdaq_100(page: str) -> tuple[list[tuple[str, str, str]], date]:
    """The ticker, name and ICB industry of every member, and the day the page says it is of."""

    def text(part: str) -> str:
        bare = re.sub(r"<(style|sup)\b.*?</\1>|<[^>]+>", "", part, flags=re.DOTALL)
        return " ".join(html.unescape(bare).split())

    start = page.find('id="constituents"')
    said = re.search(r"As of (\w+ \d{1,2}, \d{4})", text(page))
    rows = [
        [text(c) for c in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", row, re.DOTALL)]
        for row in re.findall(r"<tr\b.*?</tr>", page[start : page.find("</table>", start)], re.DOTALL)
    ]
    header = rows[0] if start >= 0 and rows else []
    if said is None or header[:2] != ["Ticker", "Company"] or "ICB Industry" not in header:
        raise ValueError("the page is not the list this script reads")
    kind = header.index("ICB Industry")
    found = [(yahoo(r[0]), r[1], r[kind]) for r in rows[1:] if len(r) == len(header)]
    if len(found) < LEAST_NASDAQ:
        raise ValueError(f"only {len(found)} members in the list")
    return found, datetime.strptime(said[1], "%B %d, %Y").date()


def write_nasdaq(page: str) -> int:
    found, as_of = nasdaq_100(page)
    write(
        FOLDER / "nasdaq100_current.csv",
        f"# The Nasdaq-100 as of {as_of}, from Wikipedia's list of its companies (CC BY-SA). "
        "Refresh: scripts/research-universe.",
        ["ticker", "name", "industry"],
        found,
    )
    return len(found)


def write(path: Path, note: str, header: list[str], rows: Iterable[Iterable[object]]) -> None:
    text = io.StringIO()
    out = csv.writer(text, lineterminator="\n")
    text.write(note + "\n")
    out.writerow(header)
    out.writerows(["" if v is None else v for v in row] for row in rows)
    path.write_text(text.getvalue(), encoding="utf-8")


def renames(past: list[str], as_of: date) -> list[tuple[str, str, str]] | None:
    """Alpaca's ``name_changes`` of the past members as ``(old, new, date)``, oldest first; None
    without keys, or when none of its rows has the fields read here."""
    settings = get_settings()
    key, secret = settings.alpaca_api_key_id, settings.alpaca_api_secret_key
    if key is None or secret is None:
        return None
    alpaca = AlpacaProvider(key.get_secret_value(), secret.get_secret_value())
    found: set[tuple[str, str, str]] = set()
    seen = 0
    for ticker in past:
        info = SymbolInfo(
            symbol=ticker, display=ticker, name=ticker, type="stock", group="", exchange="NYSE"
        )
        try:
            actions = alpaca.corporate_actions(info, SINCE, as_of)
        except ProviderError as exc:  # one member's failure is reported, not fatal
            print(f"{ticker:8} FAIL {exc}", flush=True)
            continue
        for row in actions.get("name_changes", []):
            seen += 1
            old, new = yahoo(str(row.get("old_symbol", ""))), yahoo(str(row.get("new_symbol", "")))
            if old and new and old != new:
                found.add((old, new, str(row.get("process_date", ""))))
                print(f"{old:8} -> {new} ({row.get('process_date')})", flush=True)
    if seen and not found:  # the fields are not what this script reads: keep the old file
        print(f"{seen} name changes, none with old_symbol and new_symbol: renames.csv is kept.")
        return None
    return sorted(found, key=lambda r: (r[2], r[0]))


def main() -> int:
    history = csv.reader(io.StringIO(download(HISTORY)))
    next(history)
    snapshots = [(date.fromisoformat(d), {yahoo(t) for t in s.split(",")}) for d, s in history]
    members, as_of = stays(snapshots, SINCE)
    write(
        FOLDER / "sp500_members.csv",
        f"# S&P 500 membership since {SINCE}, as of {as_of}: one row per stay in the index "
        "(last empty: still in it).\n"
        f"# {NOTE} Tickers in Yahoo form (BRK-B). Refresh: scripts/research-universe.",
        ["ticker", "first", "last"],
        members,
    )
    current = list(csv.DictReader(io.StringIO(download(CURRENT))))
    write(
        FOLDER / "sp500_current.csv",
        f"# The S&P 500 today (as of {as_of}), from fja05680/sp500 (MIT) via Wikipedia "
        "(CC BY-SA). Refresh: scripts/research-universe.",
        ["ticker", "name", "sector", "industry", "cik"],
        (
            [yahoo(r["Symbol"]), r["Security"], r["GICS Sector"], r["GICS Sub-Industry"], r["CIK"]]
            for r in current
        ),
    )
    still = {t for t, _, last in members if last is None}
    past = sorted({t for t, _, _ in members} - still)
    print(f"{len(still)} members today, {len(past)} past members, as of {as_of}.", flush=True)
    found = renames(past, as_of)
    if found is None:
        print("renames.csv is kept as it is (no Alpaca keys in .env, or see above).")
    else:
        write(
            FOLDER / "renames.csv",
            "# Renamed tickers (Alpaca's name_changes, written by scripts/research-universe on "
            "the user's machine).",
            ["old", "new", "date"],
            found,
        )
        print(f"{len(found)} renames written.")
    try:
        print(f"{write_nasdaq(nasdaq_page())} members of the Nasdaq-100 written.")
    except (urllib.error.URLError, ValueError) as exc:
        print(f"nasdaq100_current.csv is kept as it is: {exc}.")
    print(f"Written to {FOLDER}. Review 'git diff backend/config/research', then commit it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
