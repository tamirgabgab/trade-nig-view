"""A headline's tags by keyword (DT8, ADR 0128): a hand vector for each tag, whole words only, any
case, phrases across spaces and hyphens, several tags on one headline, none on another; and the
Learn page lists the rules as the code has them."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.data.news_tags import RULES, TAGS, tags

LEARN = Path(__file__).parents[4] / "docs" / "indicators" / "news-before-the-trade.md"


@pytest.mark.parametrize(
    ("headline", "expected"),
    [
        ("Apple Q4 EPS $1.64 Beats $1.60 Estimate", ["earnings"]),
        ("Morgan Stanley Maintains Overweight on Apple, Raises Price Target to $250", ["analyst"]),
        ("Shareholders File Class-Action Lawsuit Against Acme", ["legal"]),
        ("Acme To Acquire Widget Co For $2B", ["deal"]),
        ("Acme Announces $10B Buyback", ["capital"]),
        ("Acme CFO Steps Down", ["people"]),
        ("Acme Recalls 2 Million Cars", ["risk"]),
        ("Trading Halted: News Pending", ["halt"]),
        ("FDA Approves Acme's New Drug", ["regulatory"]),
        ("Fed Holds Interest Rates Steady As Inflation Cools", ["macro"]),
    ],
)
def test_one_hand_vector_for_each_tag(headline: str, expected: list[str]) -> None:
    assert tags(headline) == expected


def test_every_tag_has_a_hand_vector_above() -> None:
    assert set(TAGS) == set(RULES)
    assert len(TAGS) == 10


def test_a_word_inside_another_word_does_not_count() -> None:
    assert tags("Car Dealer Opens In Ohio") == []  # deal, not dealer
    assert tags("Federer Wins Again") == []  # Fed, not Federer
    assert tags("Second Thoughts On Halting Expansion") == []  # SEC, halt: inside words
    assert tags("Epsilon Labs Hires Nobody") == []  # EPS


def test_any_letter_case() -> None:
    assert tags("acme ceo resigns") == ["people"]
    assert tags("ACME CEO RESIGNS") == ["people"]


def test_a_phrase_across_spaces_and_hyphens() -> None:
    assert tags("Acme Plans A Stock   Split") == ["capital"]
    assert tags("Acme Rejoins Joint-Venture") == ["deal"]
    assert tags("Price Target Lowered") == ["analyst"]
    assert tags("Acme's Price Is On Target") == []  # the words, not the phrase


def test_several_tags_in_the_order_of_the_list() -> None:
    assert tags("SEC Probes Acme CEO Over Q3 Earnings") == ["earnings", "people", "regulatory"]


def test_no_tag_and_no_sentiment() -> None:
    assert tags("Acme Shares Are Trading Higher") == []
    assert tags("") == []


def test_the_learn_page_lists_the_rules_as_the_code_has_them() -> None:
    rows = re.findall(r"^\| `(\w+)` \| (.+) \|$", LEARN.read_text(encoding="utf-8"), re.MULTILINE)
    page = {tag: tuple(w.strip().strip("`") for w in words.split(", ")) for tag, words in rows}
    assert page == RULES
