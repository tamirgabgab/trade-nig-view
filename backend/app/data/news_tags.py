r"""A headline's tags by keyword (DT8, ADR 0128): what it is about, never whether it is good.

Each tag has a list of words and phrases (``RULES``, shown as they are on the Learn page
``docs/indicators/news-tags.md``). A headline has a tag when one of its words or phrases occurs in
it as a whole word, in any letter case: :math:`\text{tag} \in T(h) \iff \exists w \in W_\text{tag}:
\texttt{\textbackslash b} w \texttt{\textbackslash b} \subseteq h`. A space in a phrase matches any
run of spaces or hyphens ("class action", "class-action"). A word inside another word does not
count ("deal" is not in "dealer", "Fed" not in "Federer"). A headline may have several tags, or
none. No sentiment and no direction: a tag says what the headline names, not what it means.
"""

from __future__ import annotations

import re
from typing import get_args

from app.models.settings import NewsTag

TAGS: tuple[NewsTag, ...] = get_args(NewsTag)

#: Each tag's words and phrases, lower case (the match ignores the case).
RULES: dict[NewsTag, tuple[str, ...]] = {
    "earnings": (
        "earnings", "eps", "revenue", "revenues", "sales", "guidance", "outlook", "quarterly",
        "results", "q1", "q2", "q3", "q4", "fiscal", "profit", "beats", "misses",
    ),
    "analyst": (
        "analyst", "analysts", "upgrade", "upgrades", "upgraded", "downgrade", "downgrades",
        "downgraded", "price target", "maintains", "reiterates", "initiates", "overweight",
        "underweight", "outperform", "underperform", "equal-weight", "rating",
    ),
    "legal": (
        "lawsuit", "lawsuits", "sue", "sues", "sued", "litigation", "court", "settlement",
        "class action", "judge", "jury", "verdict", "patent", "fraud", "subpoena",
    ),
    "deal": (
        "acquire", "acquires", "acquired", "acquisition", "merger", "merge", "merges",
        "buyout", "takeover", "deal", "deals", "partnership", "partners", "agreement",
        "contract", "joint venture", "stake",
    ),
    "capital": (
        "buyback", "buy back", "repurchase", "dividend", "dividends", "offering", "ipo",
        "stock split", "debt", "notes", "bond", "bonds", "financing", "convertible",
        "capital raise",
    ),
    "people": (
        "ceo", "cfo", "coo", "cto", "chairman", "chairwoman", "president", "executive",
        "executives", "resigns", "resigned", "resignation", "appoints", "appointed", "names",
        "steps down", "board", "director", "founder", "insider",
    ),
    "risk": (
        "recall", "recalls", "warns", "warning", "cyberattack", "breach", "hack", "outage",
        "bankruptcy", "default", "layoffs", "job cuts", "shortage", "delay", "delays",
        "delayed", "short seller",
    ),
    "halt": (
        "halt", "halts", "halted", "trading halt", "suspended", "suspension", "luld",
        "circuit breaker", "resumes trading",
    ),
    "regulatory": (
        "fda", "sec", "ftc", "doj", "regulator", "regulators", "regulatory", "approval",
        "approves", "approved", "antitrust", "probe", "ban", "banned", "sanctions",
        "license", "clearance",
    ),
    "macro": (
        "fed", "federal reserve", "fomc", "interest rate", "interest rates", "rate cut",
        "rate hike", "inflation", "cpi", "ppi", "jobs report", "payrolls", "gdp", "recession",
        "treasury yields", "tariff", "tariffs", "unemployment", "economy",
    ),
}  # fmt: skip


def _pattern(words: tuple[str, ...]) -> re.Pattern[str]:
    alternatives = (r"[\s-]+".join(map(re.escape, re.split(r"[\s-]+", w))) for w in words)
    return re.compile(r"\b(?:" + "|".join(alternatives) + r")\b", re.IGNORECASE)


_PATTERNS = {tag: _pattern(words) for tag, words in RULES.items()}


def tags(headline: str) -> list[NewsTag]:
    """The tags of ``headline``, in the order of ``TAGS``."""
    return [tag for tag in TAGS if _PATTERNS[tag].search(headline)]
