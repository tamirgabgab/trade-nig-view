"""The backend's text numbers read as the frontend's ``format`` (UX4, ADR 0105)."""

import math

import pytest

from app.assistant.review import shown
from app.display import fmt


@pytest.mark.parametrize(
    ("value", "kind", "kwargs", "text"),
    [
        (12.5, "price", {}, "12.50"),
        (0.0812, "price", {"decimals": 4}, "0.0812"),
        (-1.9, "percent", {}, "\u22121.90%"),
        (0.019, "fraction", {}, "1.90%"),
        (0.0841, "fraction", {"signed": True}, "+8.41%"),
        (12345, "money", {"currency": "₪"}, "₪12,345.00"),
        (-340000, "money", {"currency": "₪", "signed": True}, "\u2212₪340,000.00"),
        (1.2345, "ratio", {}, "1.23"),
        (12.5, "bps", {}, "12.50 bps"),
        (0.0042, "stat", {}, "0.004"),
        (3.7124, "fx", {}, "3.712"),
        (1234567, "count", {}, "1,234,567"),
        (0.012345, "quantity", {}, "0.01235"),
        (12345.6, "quantity", {}, "12,350"),
        (0.5, "quantity", {}, "0.5"),
        (1e30, "money", {"currency": "$"}, "$1" + ",000" * 10 + ".00"),
        (1.005, "number", {}, "1.01"),
        (-2.345, "number", {}, "\u22122.35"),
        (-0.001, "percent", {}, "0.00%"),
        (0.001, "number", {"signed": True}, "0.00"),
        (None, "money", {}, "—"),
        (math.nan, "ratio", {}, "—"),
        (math.inf, "percent", {}, "—"),
    ],
)
def test_fmt(value: float | None, kind: str, kwargs: dict[str, object], text: str) -> None:
    assert fmt(value, kind, **kwargs) == text  # type: ignore[arg-type]


def test_a_review_fact_is_shown_by_its_kind() -> None:
    assert shown("rec_a_return_pct", 1.234) == "+1.23%"
    assert shown("brier", 0.2412) == "0.241"  # a statistic: 3 digits
    assert shown("period_trades", 4.0) == "4"
