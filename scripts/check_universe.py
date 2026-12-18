"""Check every universe symbol against the real providers (E0, ``docs/SECTORS_PLAN.md``).

Run on the user's machine from ``backend/`` (network; never in the tests)::

    uv run python ../scripts/check_universe.py

For each symbol: Yahoo's first and last daily bar (fewer than a year of bars fails), the last
close (Tel Aviv shares and funds in shekels, as ChartLab reads them), and, for a US stock, ETF or
coin with Alpaca keys in ``.env``, whether Alpaca serves its 1h bars of the last week. The bars are
counted as ChartLab keeps them (after ``validate_bars``), with the bars it drops and, on the NYSE
and Tel Aviv calendars, the open days with no bar (AB4). A symbol that fails is marked FAIL and the
check goes on with the next one. Market data only; the keys are never printed. A symbol that fails
is dropped from ``config/universe.toml`` before E0 closes.
The report is also saved to ``data/universe-check.txt``.
"""

from __future__ import annotations

import sys
from datetime import UTC, date, datetime, timedelta

from app.config import REPO_ROOT, get_settings
from app.data.providers.alpaca import AlpacaProvider, serves
from app.data.providers.base import ProviderError
from app.data.providers.yahoo import YahooProvider, in_agorot
from app.data.trading_calendar import open_days, unpriced_days
from app.data.universe import Universe
from app.data.validate import validate_bars
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval, ts_to_iso_dates
from app.models.symbols import SymbolInfo

OUT = REPO_ROOT / "data" / "universe-check.txt"
FIRST = date(1970, 1, 2)  # 1970-01-01 is period1=0 for a UTC coin: yfinance reads 0 as no start
STALE_DAYS = 6
MIN_BARS = 250  # a year of sessions: less is a series Yahoo does not really keep


def _kept(info: SymbolInfo, frame: BarFrame, dropped: int) -> list[str]:
    """What ChartLab keeps of ``frame``: the bars validation drops, and the open days with no
    bar on a calendar whose holidays are known (AB4)."""
    notes = [f"{dropped} invalid bars dropped"] if dropped else []
    calendar = open_days(info)
    if calendar is not None:
        opened, unpriced = unpriced_days(calendar, frame.time // SECONDS_PER_DAY)
        notes.append(f"unpriced {unpriced} of {opened} open days")
    return notes


def main() -> int:
    settings = get_settings()
    universe = Universe.load(settings.universe_file)
    yahoo = YahooProvider()
    key, secret = settings.alpaca_api_key_id, settings.alpaca_api_secret_key
    alpaca = (
        None
        if key is None or secret is None
        else AlpacaProvider(key.get_secret_value(), secret.get_secret_value())
    )
    today = datetime.now(UTC).date()
    lines: list[str] = []

    def report(line: str) -> None:
        lines.append(line)
        print(line, flush=True)

    report(f"{'symbol':12} {'first':10} {'last':10} {'bars':>6} {'close':>11} alpaca  note")
    failures = 0
    for info in universe.symbols:
        try:
            frame, checked = validate_bars(
                yahoo.fetch_daily(info, FIRST, today), symbol=info.symbol
            )
        except ProviderError as exc:
            failures += 1
            report(f"{info.symbol:12} FAIL Yahoo: {exc}")
            continue
        if len(frame) == 0:
            failures += 1
            report(f"{info.symbol:12} FAIL Yahoo has no daily bars")
            continue
        first, last = ts_to_iso_dates(frame.time[[0, -1]])
        notes = _kept(info, frame, checked.invalid_dropped)
        if date.fromisoformat(last) < today - timedelta(days=STALE_DAYS):
            failures += 1
            notes.append("FAIL last bar is old")
        if len(frame) < MIN_BARS:
            failures += 1
            notes.append(f"FAIL only {len(frame)} daily bars")
        if in_agorot(info):
            notes.append("ILS (read from agorot)")
        served = "-"
        if alpaca is not None and (serves(info) or info.always_open):  # a coin's too (E5)
            try:
                hours = alpaca.fetch_intraday(info, Interval.H1, today - timedelta(days=7), today)
                served = "yes" if len(hours) else "EMPTY"
            except ProviderError as exc:
                served = "FAIL"
                notes.append(f"Alpaca: {exc}")
            if served != "yes":
                failures += 1
        report(
            f"{info.symbol:12} {first} {last} {len(frame):6} {frame.close[-1]:11.2f} "
            f"{served:7} {'; '.join(notes)}"
        )
    report(f"{len(universe.symbols)} symbols, {failures} failed")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved to {OUT}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
