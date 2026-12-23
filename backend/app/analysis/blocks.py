"""What the blocks of an edited schematic are made of (LK13, ADR 0237): the names of their
parameters, the ones left out with their defaults, what a block can be changed to, and the list a
new block is picked from.

**A template** is a text of the language with empty pins (``mean(_number, 20)``), so what it is and
what it takes are the compiler's answers. Every function and operator of the language has one, and
every indicator that an expression can read (``tests/unit/test_blocks.py``)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, NamedTuple, cast

from pydantic import BaseModel, Field

from app.analysis.expr import (
    COMPARISONS,
    Bool,
    Call,
    ExpressionError,
    Node,
    Num,
    Output,
    Saved,
    Str,
    parse,
    text_of,
)
from app.analysis.expr_eval import (
    BARS_SINCE,
    BOTH,
    DAYS_TO,
    HOLES,
    INTRADAY_TIMES,
    LAGS,
    NAMES,
    PRICES,
    SOURCES,
    TIMES,
    WINDOWS,
    Kind,
    Probes,
    bind,
    readable,
    refused,
    switched_on,
)
from app.indicators.catalog import CATALOG
from app.indicators.registry import IndicatorSpec, resolve_params
from app.models.bars import Interval

#: An empty pin's name with its number.
HOLE = re.compile(rf"\b({'|'.join(HOLES)})\d*\b")
#: What the language's quotes can hold.
_WORD = re.compile(r"[A-Za-z0-9_]+")


class Param(NamedTuple):
    """A parameter of a block: a value written in the rule, not read bar by bar."""

    name: str
    default: str | None = None  # as written (None: it cannot be left out)
    options: tuple[str, ...] = ()
    key: str | None = None  # the name it is written with


_BARS, _LAST = Param("bars"), Param("bars", str(BARS_SINCE))
#: The functions' parameters, in the order they are written.
PARAMS: Mapping[str, tuple[Param, ...]] = {
    **dict.fromkeys((*LAGS, *WINDOWS, "within", "count", "held", "percentile_rank"), (_BARS,)),
    **dict.fromkeys(
        ("bars_since", "toggle", "value_when", "highest_since", "lowest_since", "count_since"),
        (_LAST,),
    ),
    "schmitt": (Param("on"), Param("off"), _LAST),
    "latch": (_LAST, Param("on one bar", f'"{BOTH[0]}"', tuple(f'"{b}"' for b in BOTH))),
    "at_least": (Param("at least"),),
    "days_to": (Param("day", None, tuple(f'"{d}"' for d in DAYS_TO)),),
}
#: ``then``'s: each is written with its word, and ``while`` takes a condition, not a value.
THEN = (Param("from", "1", (), "from"), Param("within", None, (), "within"))

#: What a block can be changed to: these take the same.
ALIKE: tuple[tuple[str, ...], ...] = (
    ("and", "or"),
    COMPARISONS,
    ("+", "-", "*", "/", "**"),
    (*WINDOWS, "percentile_rank"),
    ("lag", "change", "pct"),
    ("rising", "falling"),
    ("abs", "log", "sqrt", "sign"),
    ("min", "max"),
    ("cross_above", "cross_below"),
    ("within", "held"),
    ("rose", "fell"),
    ("highest_since", "lowest_since"),
    (*PRICES, *SOURCES),
    TIMES,
)


def _spec(node: Node) -> tuple[IndicatorSpec, Call] | None:
    call = node.base if isinstance(node, Output) else node
    if isinstance(call, Call) and call.name in CATALOG:
        return CATALOG[call.name], call
    return None


def _written(value: object) -> str:
    """A parameter's value in the language's words."""
    if isinstance(value, str):
        return value if value in NAMES else f'"{value}"'
    return text_of(Bool(value, 0) if isinstance(value, bool) else Num(float(cast("Any", value)), 0))


def _own(spec: IndicatorSpec) -> dict[str, Param]:
    """The indicator's parameters that can be written, by name."""
    out: dict[str, Param] = {}
    for p in spec.params:
        options = ("true", "false") if p.type == "bool" else p.options
        if p.type == "enum":
            options = tuple(f'"{o}"' for o in p.options if _WORD.fullmatch(o))
        out[p.name] = Param(p.label, _written(p.default), options, p.name)
    return out


def params_of(node: Node) -> tuple[list[Param], list[Param]]:
    """The parameters written in ``node``, in the text's order, and those left out."""
    if (own := _spec(node)) is not None:
        spec, call = own
        every, names = _own(spec), list(bind(spec, call))
        return [every[n] for n in names], [p for n, p in every.items() if n not in names]
    if not isinstance(node, Call):
        return [], []
    left = list(PARAMS.get(node.name, ()))
    given: list[Param] = []
    for value in node.args:
        wanted = [p for p in left if bool(p.options) == isinstance(value, Str)]
        if isinstance(value, Num | Str) and wanted:
            given.append(wanted[0])
            left.remove(wanted[0])
    return given, left


def swaps_of(op: str, node: Node) -> list[str]:
    """What the block can be changed to, itself included (empty: nothing)."""
    if (own := _spec(node)) is not None:
        spec, call = own
        names = readable(spec, resolve_params(spec, bind(spec, call)))
        alone = len(names) == 1
        ops = [spec.id if alone or n == spec.id else f"{spec.id}.{n}" for n in names]
        return ops if op in ops and not alone else []
    return [x for group in ALIKE if op in group for x in group]


# ------------------------------------------------------------------------------------ the templates


class Template(BaseModel):
    """A block to add: a text with empty pins."""

    group: str
    text: str = Field(description="What is added, with an empty pin for each input")
    label: str = Field(description="The same as it is shown")
    name: str = Field(description="In words")
    kind: Kind = Field(description="What it gives")
    takes: list[Kind] = Field(description="What its inputs take, in their order")


N, T = HOLES
_ON_BARS = "of the last bars"
#: By group: each text and its name.
_WORDS: Mapping[str, tuple[tuple[str, str], ...]] = {
    "Gates": (
        (f"{T} and {T}", "Both are true"),
        (f"{T} or {T}", "Either is true"),
        (f"not {T}", "The opposite"),
        (f"at_least(2, {T}, {T}, {T})", "So many of these are true"),
        (f"score({T}, 1, {T}, 1) >= 2", "The weights of the true ones reach a score"),
        (f"if({T}, {T}, {T})", "One condition or another"),
    ),
    "Compare": (
        (f"{N} > {N}", "Above"),
        (f"{N} >= {N}", "At or above"),
        (f"{N} < {N}", "Below"),
        (f"{N} <= {N}", "At or below"),
        (f"{N} == {N}", "Equal"),
        (f"{N} != {N}", "Not equal"),
        (f"cross_above({N}, {N})", "Crosses above"),
        (f"cross_below({N}, {N})", "Crosses below"),
        (f"rising({N}, 5)", "Higher than so many bars ago"),
        (f"falling({N}, 5)", "Lower than so many bars ago"),
        (f"schmitt({N}, 30, 35)", "Schmitt trigger: on at one level, off at the other"),
    ),
    "Time and sequence": (
        (f"{T} then {T} within 5", "One, then the other within so many bars"),
        (f"within({T}, 5)", "True on any of the last bars"),
        (f"held({T}, 5)", "True on each of the last bars"),
        (f"rose({T})", "Turned true on this bar"),
        (f"fell({T})", "Stopped being true on this bar"),
        (f"lag({T}, 1)", "The condition so many bars ago"),
        (f"count({T}, 20)", "How many of the last bars it was true on"),
        (f"bars_since({T})", "Bars since it was true"),
    ),
    "Memory": (
        (f"latch({T}, {T})", "SR or JK flip-flop: set by one, reset by the other"),
        (f"toggle({T}, {T})", "T flip-flop: turns over at each, reset by the other"),
        (f"value_when({T}, {N})", "D flip-flop: the number when it was last true"),
        (f"value_when({T}, {T})", "D flip-flop: the condition when it was last true"),
        (f"highest_since({T}, {N})", "The highest since it was true"),
        (f"lowest_since({T}, {N})", "The lowest since it was true"),
        (f"count_since({T}, {T})", "How many times since the other"),
    ),
    "Math": (
        (f"{N} + {N}", "Plus"),
        (f"{N} - {N}", "Minus"),
        (f"{N} * {N}", "Times"),
        (f"{N} / {N}", "Divided by"),
        (f"{N} ** {N}", "To the power of"),
        (f"-{N}", "Its negative"),
        (f"abs({N})", "Its size, without the sign"),
        (f"sign({N})", "Its sign: 1, 0 or -1"),
        (f"log({N})", "Natural logarithm"),
        (f"sqrt({N})", "Square root"),
        (f"min({N}, {N})", "The smaller"),
        (f"max({N}, {N})", "The larger"),
        (f"clip({N}, {N}, {N})", "Kept between a low and a high"),
        (f"if({T}, {N}, {N})", "One number or another, by a condition"),
    ),
    "Over bars": (
        (f"lag({N}, 1)", "Its value so many bars ago"),
        (f"change({N}, 1)", "Its change over so many bars"),
        (f"pct({N}, 1)", "Its change over so many bars, in %"),
        (f"mean({N}, 20)", f"Average {_ON_BARS}"),
        (f"std({N}, 20)", f"Standard deviation {_ON_BARS}"),
        (f"zscore({N}, 20)", "Standard deviations from its average"),
        (f"highest({N}, 20)", f"Highest {_ON_BARS}"),
        (f"lowest({N}, 20)", f"Lowest {_ON_BARS}"),
        (f"slope({N}, 20)", "Slope of the line through the last bars"),
        (f"percentile_rank({N}, 100)", "Its place among the last bars, in %"),
    ),
    "Price and volume": (
        *((p, f"The bar's {p}") for p in (*PRICES, "volume")),
        ("hl2", "(high + low) / 2"),
        ("hlc3", "(high + low + close) / 3"),
        ("ohlc4", "(open + high + low + close) / 4"),
        ("hlcc4", "(high + low + 2 close) / 4"),
    ),
    "Time and date": (
        ("hour", "The bar's hour"),
        ("minute", "The bar's minute"),
        ("weekday", "Day of the week, Monday is 1"),
        ("month", "Month of the year"),
        ('days_to("holiday")', "Days to the next holiday"),
        ('days_to("early_close")', "Days to the next early close"),
    ),
}


def _indicators(interval: Interval) -> Iterable[tuple[str, str]]:
    for spec in CATALOG.values():
        if refused(spec, interval) is not None:
            continue
        used = spec.defaults()
        numbers = [
            _written(p.default)
            for p in spec.params
            if p.type in ("int", "float")
            and p.name != "offset"  # the line moved sideways: left out, as people write it
            and (p.requires is None or switched_on(used.get(p.requires)))
        ]
        call = f"{spec.id}({', '.join(numbers)})"
        names = readable(spec, spec.defaults())
        labels = {o.name: o.label for o in spec.outputs}
        for n in names:
            if len(names) == 1:
                yield call, spec.name
            else:
                yield call if n == spec.id else f"{call}.{n}", f"{spec.name}: {labels[n]}"


def templates(
    interval: Interval, names: Sequence[str] = (), saved: Saved | None = None
) -> list[Template]:
    """Every block that can be added to an expression on ``interval``'s bars; ``names``: the saved
    expressions, as ``saved`` reads them."""
    listed = [(g, text, name) for g, rows in _WORDS.items() for text, name in rows
              if interval.is_intraday or text not in INTRADAY_TIMES]  # fmt: skip
    listed += [("Indicators", text, name) for text, name in _indicators(interval)]
    listed += [("Saved expressions", f"${n}", "Your saved expression") for n in names]
    out: list[Template] = []
    for group, text, name in listed:
        try:
            tree = parse(text, saved)
            kind = Probes(tree, Interval.MIN1, draft=True).parts[id(tree)].kind
        except ExpressionError:  # a saved one that read another, deleted since
            continue
        takes: list[Kind] = [HOLES[m[1]] for m in HOLE.finditer(text)]
        shown = HOLE.sub("_", text)
        out.append(Template(group=group, text=text, label=shown, name=name, kind=kind, takes=takes))
    return out
