"""The ledger's securities and their issuers (RM0, ADR 0216): what the user set for each symbol,
else what the universe suggests (``app.data.issuers``), marked not checked.

A fund the universe does not know but ``config/fund_fees.toml`` lists (VOO, CSPX.L) is a foreign
fund whatever currency it was typed in (the user's decision, 2026-12-23): Irish in London, American
else. Any other unknown symbol is a share by its currency: shekels Israeli, dollars American, unless
its ticker is known in Tel Aviv.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from app.data import fund_fees
from app.data.issuers import InfoOf, Issuer, issuer_of
from app.ledger.book import Currency, Txn

#: The currency of a trade or a dividend tells an unknown symbol's.
_TELLS = frozenset({"buy", "sell", "opening_lot", "dividend"})


@dataclass(frozen=True, slots=True)
class Security:
    symbol: str
    name: str | None
    issuer: Issuer
    #: The user confirmed or set it; else it is the suggestion.
    checked: bool


def suggest(symbol: str, currency: Currency, info_of: InfoOf) -> Issuer:
    info = info_of(symbol) or (info_of(f"{symbol}.TA") if currency == "USD" else None)
    if info is None and symbol in fund_fees.suggested():
        return Issuer("fund", "other" if symbol.endswith(".L") else "US")
    if info is None:
        return Issuer("share", "IL" if currency == "ILS" else "US")
    return issuer_of(info, info_of)


def securities(
    txns: Iterable[Txn], saved: Mapping[str, Issuer], info_of: InfoOf
) -> dict[str, Security]:
    """Every symbol traded or paid in ``txns``, sold ones too, by its name."""
    currency: dict[str, Currency] = {}
    for t in txns:
        if t.symbol is not None and t.kind in _TELLS:
            currency.setdefault(t.symbol, t.currency)
    out: dict[str, Security] = {}
    for symbol in sorted(currency):
        info, own = info_of(symbol), saved.get(symbol)
        issuer = suggest(symbol, currency[symbol], info_of) if own is None else own
        name = None if info is None else info.name
        out[symbol] = Security(symbol, name, issuer, own is not None)
    return out
