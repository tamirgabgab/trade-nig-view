"""The expression language is safe (NT3, ADR 0166): no text reaches Python's names, attributes,
imports, files or ``eval``; injections, huge texts and deep nesting fail as ``ExpressionError``
(a 422 with a column), never another exception, and the modules never call ``eval``, ``exec``,
``compile``, ``ast`` or ``getattr`` on a text."""

from __future__ import annotations

import contextlib
import re
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import (
    blocks,
    board,
    expr,
    expr_eval,
    lanes,
    machine,
    machine_watch,
    missing,
    plane,
    schematic,
    schematic_edit,
)
from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import compile_expression
from app.models.bars import Interval

ATTACKS = [
    "__import__('os').system('echo hi')",
    '__import__("os")',
    "open('/etc/passwd')",
    "eval('1')",
    "exec('x=1')",
    "compile('1', 'f', 'eval')",
    "globals()",
    "locals()['x']",
    "sma(20).__class__",
    "sma(20).__class__.__mro__",
    "close.__add__",
    "().__class__",
    "[].pop",
    "{}",
    "lambda: 1",
    "lambda x: x",
    "x if y else z",
    "close; import os",
    "import os",
    "os.system",
    "f'{close}'",
    "b'x'",
    "\\x41",
    "close[0]",
    "close[-1:]",
    "1_000",
    "0x10",
    "@decorator",
    "a := 1",
    "sma(length=__import__)",
    "sma('../../etc/passwd')",
    "$__import__",
    "days_to(__file__)",
    "getattr(close, 'x')",
    "\u202eclose",
    "close\x00",
    "1" * 600,
    "(" * 1000 + "1" + ")" * 1000,
    "-" * 499 + "1",
    "not " * 120 + "x",
    "mean(" * 100 + "close" + ", 2)" * 100,
    "x and " * 99 + "x",
    "if(__import__, 1, 2)",
    "close > 1 then __import__('os') within 5",
    "close > 1 then open > 1 within __import__",
    "x then x within 1 " * 27,
    "close > 1 then open > 1 within 1 to __import__('os')",
    "close > 1 then open > 1 within 5 while __import__('os')",
    "latch(close > 1, close < 1, '__import__')",
    "x then x within 1 while " * 21 + "x",
    "if(" * 100 + "x" + ", 1, 2)" * 50,
    "close > @level",
    "close > @__class__",
    "@level.__class__",
]


@pytest.mark.parametrize("text", ATTACKS)
def test_an_injection_fails_safely(text: str) -> None:
    with pytest.raises(ExpressionError) as e:
        compile_expression(text, Interval.D1)
    assert e.value.column >= 1
    assert e.value.status == 422


@settings(max_examples=400, deadline=None)
@given(st.text(max_size=120))
def test_any_text_compiles_or_fails_as_an_expression_error(text: str) -> None:
    with contextlib.suppress(ExpressionError):
        compile_expression(text, Interval.D1)


ALPHABET = st.sampled_from(
    ["close", "sma", "(", ")", ",", "20", ".", "upper", "and", "not", "or", "+", "-", "*", "**",
     ">", "==", "lag", "mean", "$", "x", "'ema'", "=", "1e3", "bb", " ", "then", "within",
     "5", "if", "count", "bars_since", "true", "clip", "percentile_rank", "sign", "to", "while",
     "latch", "toggle", "value_when", "highest_since", "count_since", "rose", "'set'",
     "@level", "@"]
)  # fmt: skip


@settings(max_examples=400, deadline=None)
@given(st.lists(ALPHABET, max_size=40))
def test_token_soup_compiles_or_fails_as_an_expression_error(parts: list[str]) -> None:
    with contextlib.suppress(ExpressionError):
        compile_expression(" ".join(parts), Interval.D1, {"x": "close > 1"}.get, {"level": True})


def test_the_modules_never_evaluate_a_text() -> None:
    forbidden = re.compile(
        r"(?<!\bre\.)\b(eval|exec|compile|getattr|setattr|__import__|literal_eval|importlib)\s*\(|"
        r"^\s*(import|from)\s+ast\b",
        re.MULTILINE,
    )
    language = (expr, expr_eval, blocks, schematic, schematic_edit)
    readers = (board, missing, lanes, plane, machine, machine_watch)
    for module in (*language, *readers):
        source = Path(module.__file__ or "").read_text(encoding="utf-8")
        assert not forbidden.search(source), module.__name__
