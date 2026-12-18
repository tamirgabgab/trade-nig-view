"""Numbers inside the text the backend writes for people (UX4, ADR 0105; settings DEF1, ADR 0120).

The frontend's ``format(value, kind)`` (``frontend/src/components/formatNumber.ts``) is the twin of
:func:`fmt`: text the backend builds (an agent's note, a ticket's reason, a planner's note) writes
its numbers the way the screen does, with the same Settings > Numbers (:class:`Numbers`, read from
the settings document at start and on every save). Display only: a stored or returned number keeps
its full precision; only the words around it change. Both sides are checked against one table of
vectors (``frontend/src/components/formatVectors.json``).

- The kind's digits (12.50, 1.90%); ``count`` has no point; a price its tick or the fixed digits.
- Rounding on the decimal a person reads (``repr``), as ``Intl``'s ``roundingMode``: half away from
  zero by default (1.005 -> "1.01", where ``f"{1.005:.2f}"`` gives "1.00").
- The minus is U+2212 (or brackets); ``signed`` adds "+" (unless turned off); a value that rounds
  to zero has no sign. "Red only" has no colour here, so it writes the minus.
- "%" with no space; a currency sign before the number (U+2212 then "₪1,234.00"), or as
  Settings > Currency says (DEF2: "ILS 1,234.00", "1,234.00 ₪").
- ``quantity`` with ``crypto`` keeps 4 significant digits: 0.012345 -> "0.01235".
- ``volume`` is compact (45.23M); money, numbers, quantities and counts too from the set size.
- The euro and the pound as Settings > Currency writes them; ``GBp`` (a London price) in pence,
  "1,234.50p". A shekel total with its day's ``rate`` (the caller's: no rate is looked up) is
  written in the home currency, and with ``brackets`` the other one after it (DEF5, ADR 0129).
"""

from __future__ import annotations

import math
from decimal import (
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    Context,
    Decimal,
)
from typing import Literal

from app.models.settings import AppSettings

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
    "volume",
]

MINUS = "\u2212"
# Enough digits for any float (up to 1.8e308) quantized to its decimals: the default 28 raises.
_WIDE = Context(prec=400)
_MODES = {
    "halfExpand": ROUND_HALF_UP,  # decimal's HALF_UP is half away from zero
    "halfEven": ROUND_HALF_EVEN,
    "ceil": ROUND_CEILING,
    "floor": ROUND_FLOOR,
    "trunc": ROUND_DOWN,
}
_SEPARATORS = {"comma": ",", "space": "\u202f", "none": ""}
_COMPACT_FROM = {"off": math.inf, "10K": 1e4, "100K": 1e5, "1M": 1e6, "1B": 1e9}
_COMPACT_KINDS = ("money", "number", "quantity", "count")
_SUFFIXES = {12: "T", 9: "B", 6: "M", 3: "K", 0: ""}

#: Compact notation: the largest unit (T) and the integer digits from which it is grouped.
_TOP_POWER = 12
_GROUP_FROM = 5

#: The settings document as the backend writes with it (Numbers, Currency): set at start and on
#: every save (``app.api.settings``); one value, replaced whole.
_current = {"settings": AppSettings()}
#: The signs a caller passes for the shekel and the dollar, written as Settings > Currency says.
_SHEKEL = ("\u20aa", "ILS", "NIS")
_DOLLAR = ("$", "USD")
_EURO = ("\u20ac", "EUR")
_POUND = ("\u00a3", "GBP")
PENCE = "GBp"


def use_settings(settings: AppSettings) -> None:
    """Write numbers and amounts with ``settings`` from now on."""
    _current["settings"] = settings


def _money(body: str, currency: str) -> str:
    """``body`` with its currency sign, in the set sign and place (a code is spaced: ILS 1.00)."""
    if currency == PENCE:
        return f"{body}p"
    c = _current["settings"].currency
    signs = ((_SHEKEL, c.shekel), (_DOLLAR, c.dollar), (_EURO, c.euro), (_POUND, c.pound))
    sign = next((set_ for given, set_ in signs if currency in given), currency)
    if sign == "":
        return body
    if c.place == "after":
        return f"{body} {sign}"
    return f"{sign} {body}" if sign.isalpha() else f"{sign}{body}"


def _round(value: Decimal, digits: int, mode: str) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-digits), rounding=mode, context=_WIDE)


def _group(body: str, separator: str) -> str:
    return body.replace(",", separator)


def _compact(exact: Decimal, mode: str) -> tuple[Decimal, str]:
    """``exact`` in K, M, B or T with up to 2 decimals, as ``Intl``'s compact notation: the unit
    is chosen again when the rounding reaches 1000 of it (999,999 -> "1M")."""
    power = next((p for p in (12, 9, 6, 3) if abs(exact) >= Decimal(10) ** p), 0)
    rounded = _round(exact.scaleb(-power), 2, mode)
    if abs(rounded) >= 1000 and power < _TOP_POWER:  # noqa: PLR2004 - a unit's 1000
        power += 3
        rounded = _round(exact.scaleb(-power), 2, mode)
    return rounded, _SUFFIXES[power]


def fmt(
    value: float | int | None,
    kind: Kind,
    *,
    signed: bool = False,
    currency: str = "",
    decimals: int | None = None,
    crypto: bool = False,
    rate: float | None = None,
    brackets: bool = False,
) -> str:
    """``value`` as the screen shows it; "—" when it is missing or not finite.

    ``fraction`` is a fraction shown as a percent (0.019 -> "1.90%"); ``decimals`` sets a price's
    digits (its symbol's tick); ``crypto`` gives a quantity 4 significant digits; ``rate`` is a
    shekel total's day's ₪ per $, and ``brackets`` a KPI card's total (module docstring).
    """
    if value is None or not math.isfinite(value * 100 if kind == "fraction" else value):
        return "—"
    if kind == "money" and currency in _SHEKEL and rate is not None and rate > 0:
        shekels = fmt(value, kind, signed=signed, currency=currency)
        dollars = fmt(value / rate, kind, signed=signed, currency="$")
        c = _current["settings"].currency
        main, other = (dollars, shekels) if c.home == "USD" else (shekels, dollars)
        return f"{main} ({other})" if brackets and c.brackets else main
    n = _current["settings"].numbers
    mode = _MODES[n.rounding]
    shown = value * 100 if kind == "fraction" else value
    exact = Decimal(repr(float(shown)))
    separator = _SEPARATORS[n.grouping]
    suffix = ""
    if value == 0 and n.zero == "bare":
        rounded, body = Decimal(0), "0"
    elif kind == "volume" or (
        kind in _COMPACT_KINDS and not crypto and abs(value) >= _COMPACT_FROM[n.compact]
    ):
        rounded, suffix = _compact(exact, mode)
        body = f"{abs(rounded).normalize():f}"
        whole = body.split(".")[0]
        if len(whole) >= _GROUP_FROM:  # Intl groups a compact number from 5 digits (10,000T)
            body = _group(f"{abs(rounded).normalize():,f}", separator)
    elif kind == "quantity" and crypto:  # 4 significant digits, no trailing zeros (as Intl's)
        digits = 3 - exact.adjusted() if exact != 0 else 0
        rounded = _round(exact, digits, mode)
        body = _group(f"{abs(rounded).normalize():,f}", separator)
    else:
        if kind == "price":
            digits = (
                n.price_digits if n.price == "fixed" else decimals if decimals is not None else 2
            )
        elif kind == "count":
            digits = 0
        else:
            digits = getattr(n.digits, "percent" if kind == "fraction" else kind)
        rounded = _round(exact, digits, mode)
        body = _group(f"{abs(rounded):,.{digits}f}", separator)
    unit = "%" if kind in ("percent", "fraction") else " bps" if kind == "bps" else ""
    shown_body = f"{body}{suffix}{unit}"
    text = _money(shown_body, currency) if kind == "money" else shown_body
    if rounded < 0:
        return f"({text})" if n.negative == "parens" else f"{MINUS}{text}"
    return f"+{text}" if signed and n.plus and rounded > 0 else text


def plural(n: int, word: str) -> str:
    """``n`` (a count) and ``word``, with an "s" unless one: the frontend's ``plural``."""
    return f"{fmt(n, 'count')} {word}{'' if n == 1 else 's'}"
