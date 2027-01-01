"""Learn page lint: v2 pages have the standard sections in order, and every ```lab block on any
page is valid JSON that names only registered indicators."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

import pytest

from app.api.learn import CONCEPT_PAGES
from app.config import REPO_ROOT
from app.indicators.catalog import CATALOG
from app.learn_links import anchor_of, heading_anchors

LEARN_DIR: Path = REPO_ROOT / "docs" / "indicators"  # Settings.learn_dir's default
GUIDE_DIR: Path = REPO_ROOT / "docs" / "guide"

#: Pages rewritten to the v2 structure (add a slug here once its page follows ``V2_SECTIONS``).
V2_PAGES: set[str] = {
    "alma",
    "atr",
    "auction-volume",
    "bollinger-bands",
    "dema",
    "donchian-channels",
    "ema",
    "envelope",
    "forecast-probability",
    "historical-volatility",
    "hma",
    "kama",
    "lsma",
    "ma-cross",
    "ma-ribbon",
    "macd",
    "market-regime",
    "mcginley",
    "moving-average",
    "news",
    "obv",
    "opening-range",
    "order-flow",
    "pivots",
    "previous-hlc",
    "price",
    "rsi",
    "sma",
    "smma",
    "stochastic",
    "swma",
    "t3",
    "tema",
    "value-at-risk",
    "volume-sma",
    "vwap",
    "vwma",
    "wma",
    "zlema",
}

V2_SECTIONS = (
    "What it measures",
    "Formula",
    "Defaults",
    "Warm-up",
    "How to read it",
    "Why it works",
    "Combine with",
    "Differences vs TradingView",
    "Pitfalls",
    "Exercise",
)
#: The planner's concept pages (Phase H, ADR 0025) and the sections each one has, in this order.
PLANNER_PAGES: set[str] = {
    "xirr",
    "mortgage-tracks",
    "rent-or-buy",
    "same-money",
    "overlapping-windows",
    "simulated-worlds",
    "risk-metrics",
    "what-the-answer-depends-on",
    "what-counts-as-better",
    # Phase J (ADR 0030).
    "withdrawals",
    "cost-basis",
    "sustainable-withdrawals",
    # Phase M (ADR 0096).
    "tax-years",
    "savings-vehicles",
    "retirement",
    # Phase TY (TY4, ADR 0205).
    "deposit-rules",
    # Phase TY (TY8 and TY9, ADR 0208).
    "net-worth-fan",
    "outcome-scatter",
    "waterfall",
    "breakeven-map",
    # CR2 and CR3 (ADRs 0277 and 0278).
    "constant-rates",
    "reaching-a-goal",
    # Phase MG (MG5, ADRs 0300 and 0303).
    "repay-or-invest",
    "refinancing",
    # Phase MX (MX10, ADR 0289).
    "hindsight",
    # Phase TY (TY10, ADR 0211).
    "plan-against-reality",
    "real-rate",
    # Phase K (ADR 0032): the same sections and symbol tables.
    "synthetic-symbols",
    # Phase E (ADR 0067), sector research: the same sections and symbol tables.
    "sector-returns",
    "relative-strength",
    # ADR 0068.
    "correlation",
    "sector-rotation",
    "market-breadth",
    # E6 (ADR 0071).
    "realized-volatility",
    # The paper agent (Phase 5, AG8): the same sections and symbol tables.
    "paper-trading",
    "reading-a-recommendation",
    "backtest-vs-live",
    "risk-limits",
    "meta-labeling",
    # Phase ES, the employee's equity (ES1 and ES6, ADRs 0106 and 0118).
    "income-tax",
    "espp",
    "rsu",
    "section-102",
}
PLANNER_SECTIONS = (
    "What it answers",
    "Formula",
    "Worked example",
    "How to read it",
    "Where it comes from",
    "Limits",
)
#: Phase QB's method pages (QB9, the user's answers before QB9): one template for all of them,
#: the indicators included, with the evidence, its decay after publication and the limits.
QB_PAGES: set[str] = {
    "residual-mean-reversion",
    "portfolio-optimization",
    "constrained-portfolios",
    "multiple-testing",
    "research-universe",
    "relationships",
    "factor-exposure",
    "adx",
    "supertrend",
    "keltner",
    "momentum-12-1",
    "high-52w",
    "rvol",
    "avwap",
    "beta-vs",
    "corr-vs",
    "rel-strength",
    "cross-sectional-ranking",
}
QB_SECTIONS = (
    "What it answers",
    "Formula",
    "Defaults",
    "Worked example",
    "How to read it",
    "Evidence",
    "Decay",
    "Limits",
    "Where it comes from",
)
#: Phase LP's new pages (LP11, the user's answers before LP11): one template, without QB's
#: evidence and decay (they describe rules of the app, not published studies).
LP_PAGES: set[str] = {"events-calendar", "higher-interval", "screener"}
LP_SECTIONS = (
    "What it answers",
    "Formula",
    "Defaults",
    "Worked example",
    "How to read it",
    "Limits",
    "Where it comes from",
)
#: Phase NT's pages (NT8, the user's answers before NT8): LP's template, the Expression
#: indicator's page included (extended to the whole language).
NT_PAGES: set[str] = {"watchers", "follow-up", "event-study", "research-agent", "expression"}
#: Phase XY's pages (XY1, the user's answer 7 before XY1): LP's template.
XY_PAGES: set[str] = {
    "drawdowns-rolling",
    "portfolio-returns",
    "portfolio-risk-tax",
    "portfolio-goals",
    "one-tax-year",  # Phase TX (TX4)
    "trend-portfolio",  # Phase BT's (BT2 and BT3)
}
#: XY5's and XY6's indicator pages (the user's request before XY5): LP's template too.
XY_INDICATOR_PAGES: set[str] = {
    "ichimoku",
    "parabolic-sar",
    "aroon",
    "cci",
    "mfi",
    "williams-r",
    "roc",
}
#: Phase LK's indicators (LK1 to LK5, LK16): LP's template too.
LK_INDICATOR_PAGES: set[str] = {
    "accdist",
    "chaikin-oscillator",
    "chande-momentum",
    "chandelier-exit",
    "choppiness",
    "cmf",
    "coppock",
    "drawdown",
    "efficiency-ratio",
    "efi",
    "klinger",
    "kst",
    "relative-rotation",
    "rolling-autocorrelation",
    "rolling-kurtosis",
    "rolling-sharpe",
    "rolling-skewness",
    "squeeze",
    "stochastic-rsi",
    "trix",
    "ultimate-oscillator",
    "volatility-of-volatility",
    "vortex",
}
#: Sections whose formulas reuse the symbols the Formula section's tables already gave.
REUSES_SYMBOLS = {"Worked example", "Where it comes from", "Evidence", "Decay"}
SYMBOL_TABLE = "| Symbol | Meaning | Units / typical range |"
_MATH = re.compile(r"\$\$.*?\$\$|\$[^$\n]+\$", re.DOTALL)
#: The fields each lab kind cannot do without (LabBlock.tsx shows an error line without them).
LAB_REQUIRED: dict[str, set[str]] = {
    "param": {"indicator", "vary"},
    "event": {"indicator", "output", "op", "value"},
    "combo": {"rules"},
    "replay": {"symbol", "date"},
    "filter": {"indicator"},
    "forecast": set(),
    "volatility": set(),
    "risk": set(),
    "regime": set(),
}
MAX_AGO = 500  # app.analysis.conditions.Operand.ago's bound
RULE_REQUIRED = {"label", "left", "op", "right"}
OPS = {"lt", "gt", "crosses_above", "crosses_below"}
_LAB_BLOCK = re.compile(r"^```lab[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)

ALL_PAGES = sorted(p.stem for p in LEARN_DIR.glob("*.md") if p.stem != "README")

#: `[text](learn:slug#heading)` and `[term](glossary:term)` (frontend/src/components/learnLinks.ts).
_LINK = re.compile(r"\]\((learn|glossary):([^)\s]*)\)")


def missing_sections(markdown: str, sections: tuple[str, ...] = V2_SECTIONS) -> list[str]:
    """``sections`` that are absent or out of order among the page's ``## `` headings (other
    headings may sit in between)."""
    headings = [line[3:].strip() for line in markdown.splitlines() if line.startswith("## ")]
    missing: list[str] = []
    position = 0
    for section in sections:
        try:
            position = headings.index(section, position) + 1
        except ValueError:
            missing.append(section)
    return missing


def formulas_without_symbols(markdown: str) -> list[str]:
    """The first line of every display formula (a ``$$`` block) that no symbol table follows
    before the next heading. Formulas in ``REUSES_SYMBOLS`` sections are not counted."""
    found: list[str] = []
    waiting: list[str] = []
    section, inside, first = "", False, ""
    for line in [*markdown.splitlines(), "## end"]:
        text = line.strip()
        if text == "$$":
            if inside and section not in REUSES_SYMBOLS:
                waiting.append(first)
            inside, first = not inside, ""
        elif inside:
            first = first or text
        elif text.startswith(SYMBOL_TABLE):
            waiting.clear()
        elif line.startswith(("## ", "### ")):
            found.extend(waiting)
            waiting.clear()
            if line.startswith("## "):
                section = line[3:].strip()
    return found


def indicator_ids(block: Any) -> list[str]:  # JSON: dict / list / scalar
    """Indicator ids a lab block names: every ``"indicator"`` value that is a string or an
    object with an ``"id"`` (an int is an index into the block's own list) and every id
    (string, or ``"id"`` of an object) in an ``"indicators"`` list."""
    found: list[str] = []
    if isinstance(block, dict):
        for key, value in cast("dict[str, Any]", block).items():
            if key == "indicator" and isinstance(value, str):
                found.append(value)
            # A combo rule's side: {"indicator": {"id": ..., "params": ...}, "output": ...}.
            if key == "indicator" and isinstance(value, dict):
                ref_id: Any = cast("dict[str, Any]", value).get("id")
                if isinstance(ref_id, str):
                    found.append(ref_id)
            if key == "indicators" and isinstance(value, list):
                for item in cast("list[Any]", value):
                    ref: Any = (
                        cast("dict[str, Any]", item).get("id") if isinstance(item, dict) else item
                    )
                    if isinstance(ref, str):
                        found.append(ref)
            found.extend(indicator_ids(value))
    elif isinstance(block, list):
        for item in cast("list[Any]", block):
            found.extend(indicator_ids(item))
    return found


def valid_side(side: Any) -> bool:
    """A rule side's ``ago``: an integer 0-500, and only on a series (not on a value)."""
    if not isinstance(side, dict) or "ago" not in side:
        return True
    fields = cast("dict[str, Any]", side)
    ago = fields["ago"]
    in_range = isinstance(ago, int) and not isinstance(ago, bool) and 0 <= ago <= MAX_AGO
    return in_range and "value" not in fields


def lab_blocks(markdown: str) -> list[str]:
    return _LAB_BLOCK.findall(markdown)


def test_section_checker() -> None:
    page = "\n".join(f"## {s}\ntext\n## Extra" for s in V2_SECTIONS)
    assert missing_sections(page) == []
    swapped = page.replace("## Formula", "## TMP").replace("## Defaults", "## Formula")
    assert missing_sections(swapped.replace("## TMP", "## Defaults")) == ["Defaults"]
    assert missing_sections("## What it measures\n### Formula") == list(V2_SECTIONS[1:])


def test_symbol_table_checker() -> None:
    table = f"{SYMBOL_TABLE}\n|---|---|---|\n| $x$ | a thing | ₪ |"
    page = f"## Formula\n$$\nx = 1\n$$\n{table}\n### More\n$$\ny = 2\n$$\ntext\n## Limits"
    assert formulas_without_symbols(page) == ["y = 2"]
    # Two formulas may share one table; a worked example reuses the symbols above it.
    shared = f"## Formula\n$$\nx\n$$\nand\n$$\ny\n$$\n{table}\n## Worked example\n$$\nz\n$$"
    assert formulas_without_symbols(shared) == []
    assert formulas_without_symbols("## How to read it\n$$\nq\n$$") == ["q"]


def test_lab_block_helpers() -> None:
    page = '```lab\n{"kind": "param", "indicator": "rsi"}\n```\n```python\nx\n```\n'
    assert lab_blocks(page) == ['{"kind": "param", "indicator": "rsi"}\n']
    block = {"kind": "combo", "indicators": [{"id": "ema"}, "sma"], "c": [{"indicator": 0}]}
    assert indicator_ids(block) == ["ema", "sma"]
    rule: dict[str, Any] = {
        "left": {"indicator": {"id": "rsi", "params": {}}, "output": "rsi"},
        "right": {"value": 30},
    }
    assert indicator_ids({"kind": "combo", "rules": [rule]}) == ["rsi"]


def test_anchor_rule() -> None:
    assert anchor_of("Why it works") == "why-it-works"
    assert anchor_of("`%b` and [bandwidth](learn:x)") == "b-and-bandwidth"
    assert heading_anchors("# T\n## A b\n### C\n#### D\n## The $k$\n```\n## not\n```") == {
        "a-b",
        "c",
    }


@pytest.mark.parametrize("slug", ALL_PAGES)
def test_learn_links_resolve(slug: str) -> None:
    """Every learn: link names a page (and a heading of it), every glossary: link an entry."""
    markdown = (LEARN_DIR / f"{slug}.md").read_text(encoding="utf-8")
    for scheme, target in _LINK.findall(markdown):
        if scheme == "learn":
            page, _, anchor = target.partition("#")
            # A guide chapter is served as learn:guide-<chapter> (docs/guide/<chapter>.md).
            path = (
                GUIDE_DIR / f"{page.removeprefix('guide-')}.md"
                if page.startswith("guide-")
                else LEARN_DIR / f"{page}.md"
            )
            assert path.is_file(), f"{slug}.md: no page {page!r}"
            if anchor:
                text = path.read_text(encoding="utf-8")
                assert anchor in heading_anchors(text), (
                    f"{slug}.md: no heading #{anchor} (without math) in {page}"
                )
        else:
            glossary = LEARN_DIR / "glossary.md"
            assert glossary.is_file(), f"{slug}.md links glossary:{target} but there is no glossary"
            terms = heading_anchors(glossary.read_text(encoding="utf-8"), ("### ",))
            assert target in terms, f"{slug}.md: glossary has no ### entry {target!r}"


def test_v2_pages_are_known() -> None:
    assert set(V2_PAGES) <= set(ALL_PAGES)


@pytest.mark.parametrize("slug", sorted(V2_PAGES))
def test_v2_page_has_every_section_in_order(slug: str) -> None:
    markdown = (LEARN_DIR / f"{slug}.md").read_text(encoding="utf-8")
    assert missing_sections(markdown) == [], f"{slug}.md: missing or out of order"


@pytest.mark.parametrize("slug", ALL_PAGES)
def test_lab_blocks_are_valid(slug: str) -> None:
    markdown = (LEARN_DIR / f"{slug}.md").read_text(encoding="utf-8")
    for i, text in enumerate(lab_blocks(markdown)):
        where = f"{slug}.md lab block {i}"
        try:
            block: Any = json.loads(text)
        except json.JSONDecodeError as exc:
            pytest.fail(f"{where}: invalid JSON ({exc})")
        assert isinstance(block, dict), f"{where}: not a JSON object"
        fields = cast("dict[str, Any]", block)
        kind = fields.get("kind")
        assert kind in LAB_REQUIRED, f"{where}: kind {kind!r} not in {sorted(LAB_REQUIRED)}"
        assert LAB_REQUIRED[kind] <= fields.keys(), f"{where}: needs {sorted(LAB_REQUIRED[kind])}"
        rules = cast("list[dict[str, Any]]", fields.get("rules", []))
        for rule in [fields] if kind == "event" else rules:
            assert rule.get("op") in OPS, f"{where}: op {rule.get('op')!r} not in {sorted(OPS)}"
        for j, rule in enumerate(rules):
            assert rule.keys() >= RULE_REQUIRED, f"{where} rule {j}: needs {sorted(RULE_REQUIRED)}"
        if kind == "combo":
            assert len(rules) > 0, f"{where}: no rules"
        # The same checks as the frontend's LabBlock SHAPES (a failing block shows an error line).
        if kind not in {"filter"}:
            assert fields.get("interval", "1D") in {"1D", "1h"}, f"{where}: interval is 1D or 1h"
        steps: Any = fields.get("steps", [])
        assert isinstance(steps, list), f"{where}: steps is a list of strings"
        assert all(isinstance(s, str) for s in cast("list[Any]", steps)), f"{where}: steps"
        assert isinstance(fields.get("reveal", ""), str), f"{where}: reveal is a string"
        for rule in rules:
            for side in (rule.get("left"), rule.get("right")):
                assert valid_side(side), f"{where}: ago is 0-500 bars, and only on a series"
        if kind == "filter" and "output" in fields:
            outputs = [o.name for o in CATALOG[fields["indicator"]].outputs]
            assert fields["output"] in outputs, f"{where}: output not in {outputs}"
        unknown = sorted(set(indicator_ids(block)) - CATALOG.keys())
        assert not unknown, f"{where}: unknown indicator(s) {unknown}"


def test_planner_pages_are_registered() -> None:
    assert set(ALL_PAGES) >= PLANNER_PAGES
    assert CONCEPT_PAGES.keys() >= PLANNER_PAGES


@pytest.mark.parametrize("slug", sorted(PLANNER_PAGES))
def test_planner_page_has_its_sections_and_a_symbol_table_for_every_formula(slug: str) -> None:
    markdown = (LEARN_DIR / f"{slug}.md").read_text(encoding="utf-8")
    assert missing_sections(markdown, PLANNER_SECTIONS) == [], f"{slug}.md: missing or out of order"
    assert formulas_without_symbols(markdown) == [], f"{slug}.md: a formula without its symbols"
    assert SYMBOL_TABLE in markdown
    # A bar inside math in a table row ends the cell: the row would lose its columns.
    for line in markdown.splitlines():
        if line.startswith("|"):
            assert not any("|" in math for math in _MATH.findall(line)), f"{slug}.md: {line[:60]}"
    # An unescaped % starts a TeX comment: the rest of the formula would vanish without an error.
    for math in _MATH.findall(markdown):
        assert not re.search(r"(?<!\\)%", math), f"{slug}.md: write \\% inside math: {math[:60]}"


def test_qb_pages_are_registered() -> None:
    assert set(ALL_PAGES) >= QB_PAGES
    assert not QB_PAGES & (V2_PAGES | PLANNER_PAGES)


def test_lp_pages_are_registered() -> None:
    assert set(ALL_PAGES) >= LP_PAGES
    assert CONCEPT_PAGES.keys() >= LP_PAGES
    assert not LP_PAGES & (V2_PAGES | PLANNER_PAGES | QB_PAGES)


def test_nt_pages_are_registered() -> None:
    assert set(ALL_PAGES) >= NT_PAGES
    assert CONCEPT_PAGES.keys() >= NT_PAGES - {"expression"}  # an indicator's page
    assert "notifications" in CONCEPT_PAGES  # the index, page by page
    assert not NT_PAGES & (V2_PAGES | PLANNER_PAGES | QB_PAGES | LP_PAGES)


def test_xy_pages_are_registered() -> None:
    assert set(ALL_PAGES) >= XY_PAGES
    assert CONCEPT_PAGES.keys() >= XY_PAGES
    assert not XY_PAGES & (V2_PAGES | PLANNER_PAGES | QB_PAGES | LP_PAGES | NT_PAGES)
    assert set(ALL_PAGES) >= XY_INDICATOR_PAGES
    assert {spec.learn_slug for spec in CATALOG.values()} >= XY_INDICATOR_PAGES
    assert not XY_INDICATOR_PAGES & (V2_PAGES | QB_PAGES | XY_PAGES)


def test_lk_pages_are_registered() -> None:
    assert "rules-and-logic" in CONCEPT_PAGES  # the index, page by page
    assert {spec.learn_slug for spec in CATALOG.values()} >= LK_INDICATOR_PAGES
    index = (LEARN_DIR / "rules-and-logic.md").read_text(encoding="utf-8")
    assert {page for _, page in _LINK.findall(index)} >= LK_INDICATOR_PAGES
    enforced = V2_PAGES | QB_PAGES | NT_PAGES | XY_INDICATOR_PAGES
    assert not LK_INDICATOR_PAGES & enforced


LP_TEMPLATE = LP_PAGES | NT_PAGES | XY_PAGES | XY_INDICATOR_PAGES | LK_INDICATOR_PAGES


@pytest.mark.parametrize(
    ("slug", "sections"),
    [(s, QB_SECTIONS) for s in sorted(QB_PAGES)] + [(s, LP_SECTIONS) for s in sorted(LP_TEMPLATE)],
)
def test_qb_and_lp_pages_have_their_sections_and_a_symbol_table_for_every_formula(
    slug: str, sections: tuple[str, ...]
) -> None:
    """Every Phase QB page follows ``QB_SECTIONS`` (QB9), every new Phase LP page and every
    Phase NT page ``LP_SECTIONS`` (LP11, NT8), with the planner pages' math checks."""
    markdown = (LEARN_DIR / f"{slug}.md").read_text(encoding="utf-8")
    assert missing_sections(markdown, sections) == [], f"{slug}.md: missing or out of order"
    assert formulas_without_symbols(markdown) == [], f"{slug}.md: a formula without its symbols"
    assert SYMBOL_TABLE in markdown
    for line in markdown.splitlines():
        if line.startswith("|"):
            assert not any("|" in math for math in _MATH.findall(line)), f"{slug}.md: {line[:60]}"
    for math in _MATH.findall(markdown):
        assert not re.search(r"(?<!\\)%", math), f"{slug}.md: write \\% inside math: {math[:60]}"
