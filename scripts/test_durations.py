"""Rebuild backend/tests/durations.json, each test file's seconds, from JUnit reports (AB1).

CI's ``pytest`` shards upload theirs (artifacts ``junit-1`` ... ``junit-6``); a local run writes one
with ``--junitxml``. The shards are balanced by these times (``tests/shards.py``).

    cd backend; uv run python ../scripts/test_durations.py <junit.xml> [<junit.xml> ...]
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
OUT = BACKEND / "tests" / "durations.json"


def test_file(classname: str) -> str | None:
    """``tests.unit.test_x.TestY`` → ``tests/unit/test_x.py``, the longest prefix that is a file."""
    parts = classname.split(".")
    for end in range(len(parts), 0, -1):
        path = "/".join(parts[:end]) + ".py"
        if (BACKEND / path).is_file():
            return path
    return None


def main(reports: list[str]) -> None:
    seconds: defaultdict[str, float] = defaultdict(float)
    for report in reports:
        for case in ET.parse(report).iter("testcase"):  # noqa: S314 - pytest's own reports
            path = test_file(case.get("classname", ""))
            if path is not None:
                seconds[path] += float(case.get("time", "0"))
    rounded = {k: round(v, 2) for k, v in sorted(seconds.items())}
    OUT.write_text(json.dumps(rounded, indent=0) + "\n")
    print(f"{len(seconds)} files, {sum(seconds.values()) / 60:.1f} min -> {OUT}")


if __name__ == "__main__":
    if not sys.argv[1:]:
        sys.exit(__doc__)
    main(sys.argv[1:])
