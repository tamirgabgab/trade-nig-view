"""What the assistant sends Claude (C1): the prompt names every indicator, profile and the Python
contract; the schema is one structured output accepts, with parameters Claude can fill."""

from __future__ import annotations

from typing import Any

from app.assistant.prompt import guide
from app.assistant.translate import DraftRules, draft_schema
from app.backtest.profiles import PROFILES
from app.backtest.strategy import RulesStrategy
from app.indicators.catalog import CATALOG


def _objects(node: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        found.append(node)  # pyright: ignore[reportUnknownArgumentType]
        for v in node.values():  # pyright: ignore[reportUnknownVariableType]
            found += _objects(v)
    elif isinstance(node, list):
        for v in node:  # pyright: ignore[reportUnknownVariableType]
            found += _objects(v)
    return found


def test_the_guide_names_every_indicator_profile_and_the_python_contract() -> None:
    text = guide()
    for spec in CATALOG.values():
        assert f"- {spec.id} ({spec.name}):" in text
    for profile in PROFILES.values():
        assert f"- {profile.id} ({profile.label}):" in text
    assert "rsi (Relative Strength Index): length=14 [1..5000]" in text
    assert "def signals(bars, params, ind):" in text  # the loader's contract
    assert "Each run is repeated on prefixes of the bars" in text
    assert "{profiles}" not in text


def test_the_schema_is_one_structured_output_accepts() -> None:
    schema = draft_schema()
    nodes = _objects(schema)
    unsupported = {"minimum", "maximum", "minLength", "maxLength", "multipleOf", "pattern"}
    assert not unsupported & {k for n in nodes for k in n}
    for n in nodes:
        if n.get("type") == "object":
            assert n["additionalProperties"] is False
    params = schema["$defs"]["DraftIndicator"]["properties"]["params"]
    assert params["type"] == "array"  # name and value pairs: a dict would come back empty


def test_draft_rules_become_a_rules_strategy() -> None:
    ma = {"indicator": 0, "output": "ma"}
    draft = DraftRules.model_validate(
        {
            "profile": "swing",
            "indicators": [
                {"id": "ema", "params": [{"name": "length", "value": 50}], "interval": "1D"}
            ],
            "long": {"entry": [[{"left": {"price": "close"}, "op": "gt", "right": ma}]]},
        }
    )
    s = draft.strategy()
    assert s.indicators[0].params == {"length": 50}
    assert s.indicators[0].interval == "1D"


def test_claude_writes_every_field_of_a_rules_strategy() -> None:
    """``DraftRules`` mirrors ``RulesStrategy`` (with parameters as pairs): a new field of the
    strategy model must reach Claude's schema too."""
    assert set(DraftRules.model_fields) == set(RulesStrategy.model_fields) - {"kind"}
