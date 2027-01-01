"""Show what moved in the backtest's pinned numbers, before and after (ADR 0331).

Run from ``backend``: ``uv run python ../scripts/engine_snapshot.py``. It runs the pinned backtests
(``tests/engine_runs.py``) on a throw-away folder, offline and without ``.env``, and prints a
Markdown table of the runs whose numbers are not the recorded ones. It writes nothing: with
``--write`` it then records the new numbers in ``tests/fixtures/engine``, for a round that moves
them on purpose, by the user's decision and with the table in its ADR.

Such a round meets earlier recordings of ``/api/backtest`` too (``def6``, ``lp8``, ``lp10`` and
``xy1`` in ``tests/fixtures``): each test there says how its own is recorded.
"""

from __future__ import annotations

import argparse
import logging
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from tests.engine_runs import moved, numbers, record  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="What moved in the backtest's pinned numbers")
    parser.add_argument("--write", action="store_true", help="record the new numbers")
    write = parser.parse_args().write
    logging.disable(logging.INFO)  # the test client's line for each request
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        now = numbers(Path(folder))
    rows = moved(now)
    print("\n".join(rows) or "No pinned number moved.")
    if write:
        record(now)
        print("Recorded, with any field added since. A table above goes in the round's ADR.")
    elif rows:
        print("Nothing written: --write records the new numbers.")


if __name__ == "__main__":
    main()
