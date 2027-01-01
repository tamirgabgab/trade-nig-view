"""Show what moved in the recorded numbers of the backtest and of the indicators (ADR 0331, 0332).

Run from ``backend``: ``uv run python ../scripts/engine_snapshot.py``. It runs the pinned backtests
and accounts (``tests/engine_runs.py``) on a throw-away folder, offline and without ``.env``, and
every indicator (``tests/indicator_values.py``), and prints what is not as recorded: a Markdown
table of the runs, before and after, and a line an indicator. It writes nothing: with ``--write`` it
then records the new numbers in ``tests/fixtures``, for a round that moves them on purpose, by the
user's decision and with the table in its ADR. It refuses while what moved has its old version: the
version is all that a running account is told.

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

from app.backtest.engine import ENGINE_VERSION  # noqa: E402
from app.indicators.catalog import CATALOG  # noqa: E402
from tests import engine_runs, indicator_values  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="What moved in the recorded numbers")
    parser.add_argument("--write", action="store_true", help="record the new numbers")
    write = parser.parse_args().write
    logging.disable(logging.INFO)  # the test client's line for each request
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        now = engine_runs.numbers(Path(folder))
    known = indicator_values.recorded()
    rows = engine_runs.moved({k: v for k, v in now.items() if engine_runs.recorded(k)})
    indicators = {
        k: at for k, s in CATALOG.items() if k in known and (at := indicator_values.moved(s))
    }
    print("\n".join([*rows, *(f"- {k}: {at}" for k, at in indicators.items())]) or "Nothing moved.")
    added = [k for k in now if not engine_runs.recorded(k)]
    added += [k for k, s in CATALOG.items() if indicator_values.unrecorded(s)]
    if added:
        print(f"Not recorded yet, wholly or in part: {', '.join(added)}.")

    same = [k for k in indicators if known[k][0] == CATALOG[k].version]
    # An indicator that the runs read moves them with it: only the round knows if the engine did.
    if rows and engine_runs.recorded_version() == ENGINE_VERSION:
        if indicators.keys() & engine_runs.READS:
            print("The runs read an indicator that moved: if the engine did too, raise it.")
        else:
            same.append("the engine (ENGINE_VERSION)")
    if same:
        print(f"Raise the version of: {', '.join(same)}.")
    if write and same:
        sys.exit("Nothing written.")
    if write:
        engine_runs.record(now)
        indicator_values.record()
        print("Recorded, with any field added since. A table above goes in the round's ADR.")
    elif rows or indicators or added:
        print("Nothing written: --write records the new numbers.")


if __name__ == "__main__":
    main()
