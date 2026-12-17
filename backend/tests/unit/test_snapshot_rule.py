"""The float rule of recorded snapshots (AB2, ``tests/snapshots.py``): ``got == _before(name, got)``
compares exactly only a stored document or bars read from fixtures, named here with the reason;
a snapshot of computed values goes through ``near`` (1e-12), so its last libm bit cannot fail on
another machine."""

from __future__ import annotations

import ast
from pathlib import Path

TESTS = Path(__file__).parents[1]

#: Snapshots compared exactly: their floats are typed or stored, never computed here.
EXACT = {
    "alerts": "the alerts' documents and their log (a typed level, a fixture bar's price)",
    "document": "an alert's stored document",
    "indicators": "the indicator specs (typed defaults and limits)",
    "settings": "the settings document (typed values)",
    "layout": "a layout document",
    "default_chart": "a layout document",
    "template": "a template document",
    "export": "the settings export (typed values)",
    "limits_day": "typed limits",
    "digest": "text",
    "line": "text: an alert's line",
    "lines": "text: an alert's lines",
    "bars_adj": "bars read from fixtures; the split factor is one multiplication, exact in IEEE",
    "bars_raw": "bars read from fixtures",
}


def _exact_snapshots(source: str) -> list[tuple[int, str]]:
    """``(line, name)`` of every ``x == _before(name, ...)``, an f-string's names both ways."""
    found: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Compare) and isinstance(node.ops[0], ast.Eq)):
            continue
        right = node.comparators[0]
        if isinstance(right, ast.Call) and getattr(right.func, "id", None) == "_before":
            arg = right.args[0]
            names = [arg.value] if isinstance(arg, ast.Constant) else ["bars_adj", "bars_raw"]
            found += [(node.lineno, str(n)) for n in names]
    return found


def test_only_documents_are_compared_exactly() -> None:
    wrong = [
        f"{path.relative_to(TESTS)}:{line} {name}"
        for path in sorted(TESTS.rglob("test_*.py"))
        for line, name in _exact_snapshots(path.read_text(encoding="utf-8"))
        if name not in EXACT
    ]
    assert not wrong, f"compare through near(), or name the snapshot in EXACT: {wrong}"


def test_the_scan_sees_an_exact_comparison() -> None:
    source = (
        "def t():\n"
        "    assert got == _before('equity', got)\n"
        "    assert a == near(_before('x', a))\n"
    )
    assert _exact_snapshots(source) == [(2, "equity")]
