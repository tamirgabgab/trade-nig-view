"""What a security is to the tax: a share or a fund, and the country of its issuer (RM0, ADR 0216).

A share of an Israeli resident company or fund is an Israeli asset wherever it trades (the Income
Tax Ordinance, section 89(b)(3)(c)); every other is an asset abroad. The universe does not know an
issuer's country, so :func:`issuer_of` proposes it from the currency and the type, and from the
same ticker in Tel Aviv when the names start alike (``TEVA`` beside ``TEVA.TA``, "Teva"). A
guess for an Israeli company that trades only in New York or a foreign fund that trades in Tel
Aviv: the real portfolio's are the user's to set, and a Planner plan says what it assumed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from app.models.symbols import SymbolInfo

IssuerKind = Literal["share", "fund"]
Country = Literal["IL", "US", "other"]
InfoOf = Callable[[str], SymbolInfo | None]


@dataclass(frozen=True, slots=True)
class Issuer:
    kind: IssuerKind
    country: Country

    @property
    def abroad(self) -> bool:
        return self.country != "IL"

    @property
    def israeli_fund(self) -> bool:
        """An Israeli mutual fund, as an ETF of Tel Aviv is: what it pays out is no dividend a
        loss is set against (circular 10/2025, 3.7)."""
        return self.kind == "fund" and self.country == "IL"


def _first_word(info: SymbolInfo) -> list[str]:
    return info.name.casefold().split()[:1]


def issuer_of(info: SymbolInfo, info_of: InfoOf) -> Issuer:
    """The issuer ``info`` suggests; ``info_of`` knows the symbols (``Universe.resolve``)."""
    if info.currency == "USD":
        twin = info_of(f"{info.symbol}.TA")
        if twin is not None and _first_word(twin) == _first_word(info):
            info = twin
    kind: IssuerKind = "fund" if info.type == "etf" else "share"
    if info.currency == "ILS":
        return Issuer(kind, "IL")
    listed = info.type in ("stock", "etf", "index") and info.currency == "USD"
    return Issuer(kind, "US" if listed else "other")
