"""Refresh the average mortgage rates the early-repayment fee is computed with (MG1, ADR 0300):
``backend/config/mortgage_rates``.

The Bank of Israel publishes them every month in two old Excel files, by the time left. ``xlrd``
reads them; it is not a dependency of ChartLab, only brought for this run (network; never in the
tests)::

    cd backend; uv run --with xlrd python ../scripts/mortgage_rates.py

Review the diff, then commit the files. A row that looks wrong stops the run and writes nothing:
check it against the Bank's page and add it to ``CORRECTIONS``.
"""

import csv
import io
import sys
import urllib.request
from datetime import date, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import xlrd

PAGE = "https://www.boi.org.il/boi_files/Pikuah/"
OUT = Path(__file__).parents[1] / "backend" / "config" / "mortgage_rates"
EXCEL_DAY_0 = date(1899, 12, 30)
#: Our file: the Bank's, its sheet, the first row, and the longest time left of each column (the
#: sheet runs from the longest to the shortest, after an average of them all).
FILES = {
    "unlinked": ("mashfix.xls", 0, 7, ("1", "5", "10", "15", "20", "25", "more")),
    "linked": ("pribmash.xls", 2, 6, ("5", "10", "15", "20", "25", "more")),
}
#: The Bank's typing errors: the day a month's rates came into force. August 2026 says 2026-10-31,
#: after September's; the linked file and the Bank's calendar say mid September.
CORRECTIONS = {("unlinked", "2026-08"): date(2026, 9, 15)}


def day(value: object) -> date:
    if isinstance(value, float):
        return EXCEL_DAY_0 + timedelta(days=int(value))
    return datetime.strptime(str(value).strip(), "%d/%m/%Y").date()


def following(month: str) -> date:
    """The 1st of the month after ``month``."""
    year, number = map(int, month.split("-"))
    return date(year + number // 12, number % 12 + 1, 1)


def read(name: str) -> list[list[str]]:
    file, sheet_at, first, buckets = FILES[name]
    request = urllib.request.Request(PAGE + file, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        sheet = xlrd.open_workbook(file_contents=reply.read()).sheet_by_index(sheet_at)
    n = len(buckets)
    rows: list[tuple[str, date, list[float]]] = []
    for r in range(first, sheet.nrows):
        cells = [c.value for c in sheet.row(r)]
        if cells[1] == "":  # a note under the table
            continue
        month = day(cells[n + 2]).strftime("%Y-%m")
        start = CORRECTIONS.get((name, month)) or day(cells[n + 1])
        rows.append((month, start, [float(v) for v in cells[n:0:-1]]))
    rows.sort()
    for month, start, rates in rows:
        after = following(month)
        if not after <= start < after + timedelta(days=28) or not all(0 < v < 15 for v in rates):
            raise ValueError(f"{name}: {month} counts from {start} with {rates}")
    for (a, _, _), (b, _, _) in pairwise(rows):
        if b != following(a).strftime("%Y-%m"):
            raise ValueError(f"{name}: {a} is followed by {b}")
    return [
        ["month", "from", *buckets],
        *([m, d.isoformat(), *(f"{v:.6g}" for v in rates)] for m, d, rates in rows),
    ]


def main() -> int:
    tables = {name: read(name) for name in FILES}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        text = io.StringIO()
        csv.writer(text, lineterminator="\n").writerows(rows)
        (OUT / f"{name}.csv").write_text(text.getvalue(), encoding="utf-8", newline="\n")
        print(f"OK   {name:9} {len(rows) - 1} months, {rows[1][0]} to {rows[-1][0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
