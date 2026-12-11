"""DT17: the check's price age in words, one unit singular (DT16's open table, "1 minutes")."""

from __future__ import annotations

from app.analysis.pre_trade import _age  # pyright: ignore[reportPrivateUsage]


def test_one_of_a_unit_is_singular() -> None:
    assert _age(60) == "1 minute"
    assert _age(150) == "3 minutes"
    assert _age(3600 * 1.6) == "2 hours"
    assert _age(36 * 3600) == "2 days"
    assert _age(20) == "0 minutes"
