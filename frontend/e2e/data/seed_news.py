"""Seed AAPL's news headlines (E9), as the backfill queue and the poll would store them.

The e2e backend is offline: no provider has news, so the News tab and the chart's marks would be
empty there. This writes one synthetic headline at noon UTC on every weekday from 2024, eight
more on each of ``BURSTS`` (unusual days), and one after the last bar's close. Synthetic like every
e2e file: not real news.

Run by ``e2e/serve-backend.mjs`` as ``seed_flow`` is::

    uv run python -m seed_news
"""

from __future__ import annotations

import os
from datetime import UTC, date, datetime
from pathlib import Path

from app.data.cache.news_cache import NewsCache
from app.data.news import Headline
from app.models.bars import date_to_ts

FIRST, LAST = date(2024, 1, 1), date(2026, 11, 21)
BURSTS = (date(2026, 6, 1), date(2026, 9, 1), date(2026, 10, 15))
AFTER_CLOSE = int(datetime(2026, 11, 20, 22, tzinfo=UTC).timestamp())
SATURDAY = 5


def item(time: int, text: str) -> Headline:
    return Headline(time, time, text, "e2e", f"https://example.com/e2e/{time}", ("AAPL",))


def main(data_dir: Path) -> None:
    days = range(date_to_ts(FIRST), date_to_ts(LAST), 86_400)
    weekdays = [t for t in days if datetime.fromtimestamp(t, UTC).weekday() < SATURDAY]
    found = [item(t + 12 * 3600, "Daily note") for t in weekdays]
    found += [item(date_to_ts(d) + 15 * 3600 + k, f"Burst {k}") for d in BURSTS for k in range(8)]
    found.append(item(AFTER_CLOSE, "After the close"))
    NewsCache(data_dir / "bars.db").store(["AAPL"], date_to_ts(FIRST), date_to_ts(LAST), found)


if __name__ == "__main__":
    main(Path(os.environ["CHARTLAB_DATA_DIR"]))
