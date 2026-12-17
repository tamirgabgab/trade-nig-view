"""Split the test files into N shards of about equal time (AB1, ADR 0174).

``durations.json`` holds the measured seconds of each test file (``scripts/test_durations.py``
writes it from a JUnit report). A file it does not know yet weighs ``UNKNOWN_S`` per test. The files
go, heaviest first, to the lightest shard so far (longest processing time first); ties break by
name, so every shard of the same run computes the same split and each file lands in exactly one.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

DURATIONS = Path(__file__).parent / "durations.json"
UNKNOWN_S = 0.5  # a new file's seconds per test, until durations.json is refreshed


def parse(spec: str) -> tuple[int, int]:
    """``"2/5"`` → ``(2, 5)``: the 1-based shard and the count."""
    k, _, n = spec.partition("/")
    shard, count = int(k), int(n)
    if not 1 <= shard <= count:
        raise ValueError(f"--shard {spec}: expected K/N with 1 <= K <= N")
    return shard, count


def assign(weights: dict[str, float], count: int) -> dict[str, int]:
    """Each file's shard (0-based): heaviest first, onto the lightest shard so far."""
    loads = [0.0] * count
    out: dict[str, int] = {}
    for name, weight in sorted(weights.items(), key=lambda kv: (-kv[1], kv[0])):
        k = loads.index(min(loads))
        out[name] = k
        loads[k] += weight
    return out


def weights(files: Iterable[str], known: dict[str, float]) -> dict[str, float]:
    """The measured seconds of each file, or ``UNKNOWN_S`` per test for a file not measured."""
    counts = Counter(files)
    return {f: known.get(f, UNKNOWN_S * n) for f, n in counts.items()}


def measured() -> dict[str, float]:
    return json.loads(DURATIONS.read_text()) if DURATIONS.exists() else {}
