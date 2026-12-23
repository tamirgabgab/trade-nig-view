"""The watchers' templates (NT2) as the frontend sends them (``watcherTemplatesSaved.json``, checked
against ``watcherTemplates.ts`` by its vitest): each a valid watcher on daily bars. The state
machines' (LK14, ``machineTemplates.json``, which the form reads itself): each also rings."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.analysis.machine import compiled, run
from app.data.alerts import WatcherRule
from app.indicators.expr import context
from tests.golden.harness import golden_frames

COMPONENTS = Path(__file__).parents[3] / "frontend" / "src" / "components"


def _read(name: str) -> Any:
    return json.loads((COMPONENTS / name).read_text(encoding="utf-8"))


TEMPLATES: dict[str, dict[str, object]] = _read("watcherTemplatesSaved.json")
MACHINES: dict[str, Any] = {t["id"]: t["machine"] for t in _read("machineTemplates.json")}


@pytest.mark.parametrize("template", sorted(TEMPLATES))
def test_a_template_is_a_valid_daily_watcher(template: str) -> None:
    rule = WatcherRule.model_validate({"kind": "watcher", "filters": TEMPLATES[template]})
    assert rule.interval == "1D"
    assert rule.filters.groups


@pytest.mark.parametrize("template", sorted(MACHINES))
def test_a_state_machine_template_goes_all_the_way_on_daily_bars(template: str) -> None:
    rule = WatcherRule.model_validate(
        {"kind": "watcher", "filters": {}, "machine": MACHINES[template]}
    )
    assert rule.machine is not None
    machine = compiled(rule.machine, rule.interval)
    entered: set[int] = set()
    for frame in golden_frames().values():
        ctx = context(frame, {"calendar": "auto", "zone": "auto"})
        entered |= {step.state for step in run(machine, ctx).steps}
    assert entered == set(range(len(machine.states)))
