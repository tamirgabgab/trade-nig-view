"""The watchers' templates (NT2) as the frontend sends them (``watcherTemplatesSaved.json``, checked
against ``watcherTemplates.ts`` by its vitest): each a valid watcher on daily bars."""

import json
from pathlib import Path

import pytest

from app.data.alerts import WatcherRule

SAVED = Path(__file__).parents[3] / "frontend" / "src" / "components" / "watcherTemplatesSaved.json"
TEMPLATES: dict[str, dict[str, object]] = json.loads(SAVED.read_text(encoding="utf-8"))


@pytest.mark.parametrize("template", sorted(TEMPLATES))
def test_a_template_is_a_valid_daily_watcher(template: str) -> None:
    rule = WatcherRule.model_validate({"kind": "watcher", "filters": TEMPLATES[template]})
    assert rule.interval == "1D"
    assert rule.filters.groups
