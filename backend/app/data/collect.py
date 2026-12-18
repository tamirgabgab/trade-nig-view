"""Collect intraday history: ``uv run python -m app.data.collect`` (``scripts/collect-intraday``).

Yahoo keeps ``1m`` bars for 30 days, ``5m`` for 60 and ``1h`` for 730; the cache keeps every bar
it ever stored. Run once a day (``scripts/install-collector.ps1`` schedules it after the US close),
this refreshes those base intervals for every symbol of every saved watchlist (the whole universe
while none is saved), so local history grows without gaps even when the app stays closed.

Only what cannot be recovered later is collected (E1, ADR 0066): a series Alpaca serves back to
2016 is left to the backfill queue (``app.data.backfill``), which can download it any day, and
this process would add a second token bucket against Alpaca's limit. Daily bars are refreshed
for every symbol.

``--backfill SINCE SYMBOL...`` (e.g. ``--backfill 2016-01-01 AAPL SPY``) extends the Alpaca
series of the symbols named back to ``SINCE`` instead (ADR 0042; about 60-100 MB of ``1m`` bars a
symbol for ten years). Yahoo's series cannot go back: ``alpaca`` must be in ``DATA_PROVIDERS``.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from datetime import date

from app.api.watchlists import WatchlistNotFoundError, list_watchlists
from app.config import get_settings
from app.data.bar_service import BarService
from app.data.cache.bar_cache import BarCache
from app.data.universe import Universe
from app.errors import DataUnavailableError
from app.main import build_providers
from app.models.bars import Interval, ts_to_date
from app.settings_live import started
from app.storage.added_symbols import script_universe
from app.storage.documents import DocumentStore

COLLECTED = (Interval.MIN1, Interval.MIN5, Interval.H1)
"""The intraday bases: collected for a symbol unless the backfill queue has them."""


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    _, settings = started(get_settings())  # the providers and Offline as the app's (DEF5)
    if settings.offline:
        print("OFFLINE=1 serves fixtures only: nothing to collect.")
        return 1
    universe = script_universe(settings.universe_file, settings.chartlab_data_dir / "app.db")
    service = BarService(
        universe,
        BarCache(settings.chartlab_data_dir / "bars.db"),
        build_providers(settings),
        refresh_ttl_s=0.0,
        minute_ttl_s=0.0,
    )
    if args[:1] == ["--backfill"]:
        return backfill(service, universe, args[1:])
    store = DocumentStore(
        settings.chartlab_data_dir / "app.db", "watchlists", WatchlistNotFoundError
    )
    lists = list_watchlists(universe, store).watchlists
    store.close()
    symbols = list(
        dict.fromkeys(s for w in lists for section in w.sections for s in section.symbols)
    )

    failures = collected = 0
    for symbol in symbols:
        info = universe.resolve(symbol)
        if info is None:
            continue
        for base in (Interval.D1, *COLLECTED):
            if service.backfills(info, base):
                continue
            try:
                frame = service.history(info, base).frame
            except DataUnavailableError as exc:
                failures += 1
                print(f"FAIL {symbol:10} {base:3} {exc.detail}")
                continue
            collected += 1
            since = ts_to_date(int(frame.time[0])) if len(frame) else "-"
            print(f"OK   {symbol:10} {base:3} {len(frame):7} bars since {since}")
    print(f"\n{len(symbols)} symbols, {collected} collected, {failures} failed")
    # Some symbols never have minute bars (Yahoo serves none): fail only when nothing came.
    return 0 if collected else 1


def backfill(service: BarService, universe: Universe, args: list[str]) -> int:
    """``--backfill SINCE SYMBOL...``: extend each symbol's Alpaca 1m, 5m and 1h series back."""
    try:
        since = date.fromisoformat(args[0])
    except (IndexError, ValueError):
        print("Usage: collect --backfill YYYY-MM-DD SYMBOL [SYMBOL ...]")
        return 2
    failures = 0
    for symbol in args[1:]:
        info = universe.resolve(symbol)
        if info is None:
            failures += 1
            print(f"FAIL {symbol:10} not in the universe")
            continue
        for base in COLLECTED:
            try:
                chunks = service.backfill(info, base, since)
                cached = service.history(info, base)
            except DataUnavailableError as exc:
                failures += 1
                print(f"FAIL {symbol:10} {base:3} {exc.detail}")
                continue
            first = ts_to_date(int(cached.frame.time[0])) if len(cached.frame) else "-"
            note = "" if cached.source == "alpaca" else f"  (from {cached.source}: no backfill)"
            print(
                f"OK   {symbol:10} {base:3} {len(cached.frame):8} bars since {first}, "
                f"{chunks} chunks{note}"
            )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
