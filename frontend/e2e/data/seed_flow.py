"""Seed the order flow of AAPL's last e2e sessions (E10), as the backfill queue would store it.

The e2e backend is offline: no provider has trades and quotes, so the Order Flow indicator would
be empty there. This writes synthetic sums into the run's cache (``bars.db`` in the data
directory given): each 5m bar's volume split over its minutes into buy, sell and unclassified
shares by a seeded generator. Synthetic like every e2e file: not real order flow.

Run by ``e2e/serve-backend.mjs`` before the server starts, from ``backend/`` with this folder on
``PYTHONPATH`` and the run's data directory in ``CHARTLAB_DATA_DIR`` (no path is an argument: a
space in one would split it under the Windows shell)::

    uv run python -m seed_flow
"""

from __future__ import annotations

import csv
import os
from datetime import datetime
from pathlib import Path

import numpy as np

from app.data.cache.flow_cache import FlowCache
from app.data.flow_service import CHUNK_S
from app.data.order_flow import Carry, FlowSums

SESSIONS = 3
BARS_PER_SESSION = 78


def main(data_dir: Path) -> None:
    with (Path(__file__).parent / "5m" / "AAPL.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))[-SESSIONS * BARS_PER_SESSION :]
    rng = np.random.default_rng(20261201)
    cache = FlowCache(data_dir / "bars.db")
    for row in rows:
        start = int(datetime.fromisoformat(row["time"].replace("Z", "+00:00")).timestamp())
        minute = start + 60 * np.arange(CHUNK_S // 60, dtype=np.int64)
        volume = np.full(len(minute), float(row["volume"]) / len(minute))
        buy = rng.uniform(0.25, 0.65, len(minute))
        other = 0.1
        sums = FlowSums(minute, volume * buy, volume * (1 - other - buy), volume * other)
        cache.store("AAPL", sums, start, Carry(float(row["close"]), 1), 1.0)


if __name__ == "__main__":
    main(Path(os.environ["CHARTLAB_DATA_DIR"]))
