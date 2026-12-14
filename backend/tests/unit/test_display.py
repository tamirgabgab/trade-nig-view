"""The backend's text numbers read as the frontend's ``format`` (UX4, ADR 0105)."""

import json
import math
from decimal import ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR, ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app import display
from app.assistant.review import shown
from app.display import fmt, plural
from app.models.settings import AppSettings, Currency, Numbers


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
        (0.012345, "quantity", {"crypto": True}, "0.01235"),
        (12345.6, "quantity", {"crypto": True}, "12,350"),
        (0.5, "quantity", {"crypto": True}, "0.5"),
        (47.2895, "quantity", {}, "47.29"),
        (45_230_000, "volume", {}, "45.23M"),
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


# --- Settings > Numbers (DEF1, ADR 0120) ---------------------------------------------------------


#: The vectors the frontend's ``format`` passes too: one table, two formatters.
VECTORS = json.loads(
    (
        Path(__file__).parents[3] / "frontend" / "src" / "components" / "formatVectors.json"
    ).read_text(encoding="utf-8")
)


@pytest.mark.parametrize(
    "vector", VECTORS, ids=lambda v: f"{v['kind']}:{v['value']}:{v['settings']}"
)
def test_fmt_passes_the_shared_vectors(vector: dict[str, object]) -> None:
    display.use_settings(
        AppSettings(
            numbers=Numbers.model_validate(vector["settings"]),
            currency=Currency.model_validate(vector.get("currency", {})),
        )
    )
    opts: dict[str, object] = vector["opts"]  # type: ignore[assignment]
    assert fmt(vector["value"], vector["kind"], **opts) == vector["text"]  # type: ignore[arg-type]


_MODES = {
    "halfExpand": ROUND_HALF_UP,
    "halfEven": ROUND_HALF_EVEN,
    "ceil": ROUND_CEILING,
    "floor": ROUND_FLOOR,
    "trunc": ROUND_DOWN,
}


@given(
    value=st.floats(min_value=-1e9, max_value=1e9, allow_nan=False),
    mode=st.sampled_from(list(_MODES)),
    digits=st.integers(min_value=0, max_value=2),
)
def test_every_rounding_mode_moves_the_value_its_way(value: float, mode: str, digits: int) -> None:
    """Property: the shown number is the decimal a person reads rounded by the mode: within one
    step of it, on the mode's side (ceil up, floor down, trunc toward zero, the halves nearest)."""
    numbers = {"rounding": mode, "digits": {"number": digits}, "grouping": "none"}
    display.use_settings(AppSettings(numbers=Numbers.model_validate(numbers)))
    text = fmt(value, "number")
    shown = Decimal(text.replace(display.MINUS, "-"))
    exact = Decimal(repr(value))
    step = Decimal(1).scaleb(-digits)
    assert abs(shown - exact) <= step
    if mode == "ceil":
        assert shown >= exact
    elif mode == "floor":
        assert shown <= exact
    elif mode == "trunc":
        assert abs(shown) <= abs(exact)
    else:
        assert abs(shown - exact) <= step / 2
    assert shown == exact.quantize(step, rounding=_MODES[mode])


def test_plural_counts_one_in_the_singular() -> None:
    assert [plural(n, "run") for n in (0, 1, 2, 1234)] == [
        "0 runs",
        "1 run",
        "2 runs",
        "1,234 runs",
    ]
