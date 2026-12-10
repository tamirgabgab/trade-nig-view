# ADR 0139 — My indicators and drawing tools: Save as my default on their panels, copied in when added; the tool options in app.db (DEF10)

- Status: Accepted (2026-12-10). Round DEF10 of `docs/DEF_PLAN.md` (section 19); the user's answers are in
  "Answers (2026-12-10, before DEF10)". Builds on ADR 0119 (the settings document and my defaults), 0125 (the
  default chart), 0076 (the indicators dialog's favourites) and 0036 (a strategy's `SPEC`).

## Context
Every indicator opened with the registry's params and styles, and every drawing with one fixed style (thin for the
tools drawn by fills). The indicators dialog's favourites and recent ones (`chartlab.indicatorPicks`) and the
drawing tools' magnet, Stay in drawing mode, last tool of each group and icon (`chartlab.drawingTools`) lived in
this browser only. DEF4's answer 6 fixed the order: what the chart holds, then my default, then the registry.

## Decision
- **The document gains `tools`** (favourites, recent, magnet, stay_in_drawing, last_tool, icon) and
  `my_defaults.indicators` (by indicator id: the params and the outputs' styles that differ from the registry) and
  `my_defaults.drawings` (by tool: colour, width, line style, a rectangle's fill, a text's size). A layout's and the
  default chart's output style gains `line_style` and `visible`. Nothing moved, so **`SCHEMA_VERSION` stays 3**; a v3
  document from before reads with today's values.
- **Copied in, never read as a fallback.** `addIndicator` builds a new instance from the registry, then my default,
  then the caller's explicit params; `newDrawing` from the tool's my default or the app's look. What is on a chart,
  in a saved layout or in the default chart keeps its own values, and the backend's compute never reads my defaults:
  for the same params a value is the same with or without them (a hypothesis property, with `check_no_lookahead`).
- **Validated where it changes.** `PUT /api/settings` checks each indicator entry that differs from the stored one
  against the registry (`resolve_params`, the outputs, a line style on a line output only) and answers 422; a stale
  stored entry does not block an unrelated save, and the frontend drops what the registry no longer takes
  (`checked`), as DEF4 answer 7. A drawing's fields are bounded by the model.
- **The panels:** the indicator panel gains Visible and a line style per output, **Save as my default** (only the
  differences are kept) and **Reset to app default** (with Undo); its Reset to defaults goes to my default first.
  The drawing panel gains the same two buttons under Style.
- **Settings › Indicators & drawings:** the tool options, the favourites, and my indicators and drawing tools with
  their fields (from the spec, within its limits) and Delete with Undo. Reset section puts the options back and
  keeps the favourites, the recent ones and my defaults.
- **The move-in:** the local copies move to `chartlab.tools.picks` and `chartlab.tools.drawing`; the old keys are
  read once after the first successful load of the document, applied over it and removed, so nothing is lost while
  the backend is down. `last_tool` keeps only tools that exist (the document refuses others).

## Consequences
- At the registry's defaults nothing moves: the fixtures recorded before DEF10 (`tests/fixtures/def10_*_before.json`:
  the registry, every indicator, a layout and a default chart) match.
- Adding an indicator still needs no frontend change: my defaults are keyed by id and checked against its spec.
- Strategies keep their `SPEC` defaults (ADR 0036).
