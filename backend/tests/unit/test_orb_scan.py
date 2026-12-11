"""DT17 (ADR 0142): the scan's "expired" waits for the entry window's last bar, which the
provider lands a few seconds after its close; directed, beside the golden model's tests."""

from __future__ import annotations

from app.analysis import orb_scan as orb
from app.models.bars import BarFrame
from tests.golden.test_golden_orb_scan import CALENDAR, FIRST, _frame


def test_expired_waits_for_the_windows_last_bar() -> None:
    o = float(CALENDAR[1][FIRST])
    end = o + 6 * 300  # the window's last bar opens at o + 1500
    full = _frame([10, 10.2, 10.1, 10.3, 10.2, 10.1], [10.3, 10.5, 10.2, 10.4, 10.3, 10.2],
                  [9.5, 10.0, 9.9, 10.0, 9.9, 9.8], [100] * 6)  # fmt: skip
    late = full.take(slice(0, 5))  # the last bar is not in yet

    def at(f: BarFrame, now: float) -> str:
        return orb.orb_state(f, opens=o, window_end=end, now=now, minutes=15, side="short",
                             volume_x=None).state  # fmt: skip

    assert at(late, end + 5) == "waiting"  # its close may still trigger: not expired yet
    assert at(full, end + 5) == "expired"  # it is in, and did not
    assert at(late, end + 300) == "expired"  # a bar's grace, then the window is over
