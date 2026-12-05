"""Numbers inside the text the backend writes for people (UX4, ADR 0105).

The frontend's ``format(value, kind)`` (``frontend/src/components/formatNumber.ts``) has the same
digits table; text the backend builds (an agent's note, a ticket's reason, a planner's note) writes
its numbers with :func:`fmt` so they read as the screen's do. Display only: a stored or returned
number keeps its full precision; only the words around it change.

- Exactly the kind's digits (12.50, 1.90%); ``count`` has no point.
- Rounding is half away from zero on the decimal a person reads (``repr``), as ``Intl``'s
  ``halfExpand``: 1.005 -> "1.01", where ``f"{1.005:.2f}"`` gives "1.00".
- The minus is U+2212 (the true minus); ``signed`` adds "+"; a value that rounds to zero has
  no sign.
- "%" with no space; a currency sign before the number (U+2212 then "₪1,234.00").
- ``quantity`` (a crypto's fractional units) keeps 4 significant digits: 0.012345 -> "0.01235".
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Context, Decimal
from typing import Literal

Kind = Literal[
    "price",
    "percent",
    "fraction",
    "money",
    "ratio",
    "number",
    "bps",
    "stat",
    "fx",
    "quantity",
    "count",
]

DIGITS: dict[str, int] = {
    "price": 2,
    "percent": 2,
    "fraction": 2,
    "money": 2,
    "ratio": 2,
    "number": 2,
    "bps": 2,
    "stat": 3,
    "fx": 3,
    "quantity": 4,  # significant digits, not decimals
    "count": 0,
}

MINUS = "\u2212"
# Enough digits for any float (up to 1.8e308) quantized to its decimals: the default 28 raises.
_WIDE = Context(prec=400)


def fmt(
    value: float | int | None,
    kind: Kind,
    *,
    signed: bool = False,
    currency: str = "",
    decimals: int | None = None,
) -> str:
    """``value`` as the screen shows it; "—" when it is missing or not finite.

    ``fraction`` is a fraction shown as a percent (0.019 -> "1.90%"); ``decimals`` sets a price's
    digits (its symbol's tick).
    """
    if value is None or not math.isfinite(value):
        return "—"
    shown = value * 100 if kind == "fraction" else value
    exact = Decimal(repr(float(shown)))
    digits = decimals if kind == "price" and decimals is not None else DIGITS[kind]
    if kind == "quantity":  # significant digits, no trailing zeros (as Intl's)
        digits = DIGITS["quantity"] - 1 - exact.adjusted() if exact != 0 else 0
    step = Decimal(1).scaleb(-digits)
    rounded = exact.quantize(step, rounding=ROUND_HALF_UP, context=_WIDE)
    body = f"{abs(rounded).normalize():,f}" if kind == "quantity" else f"{abs(rounded):,.{digits}f}"
    sign = "" if rounded == 0 else MINUS if rounded < 0 else "+" if signed else ""
    unit = "%" if kind in ("percent", "fraction") else " bps" if kind == "bps" else ""
    return f"{sign}{currency if kind == 'money' else ''}{body}{unit}"
