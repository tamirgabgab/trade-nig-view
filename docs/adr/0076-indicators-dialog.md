# ADR 0076 — The indicators dialog: groups, a preview on the chart, favourites and recents

- Status: Accepted (2026-12-01)

## Context
The "/" dialog was one long list of the registry, grouped by a category list kept in the frontend. With 41
indicators the user could not tell what an indicator does before adding it, and found the ones they use again by
typing. G7 (`docs/DESIGN_PLAN.md`) asked for categories, favourites, recently used, a one-line description and a
preview. The user's answers (2026-12-01): three columns (A); a small live chart on the chart's last 120 bars with
default inputs, in SVG (A); and both registry changes, a `category_label` in the API and `opening_range` marked
intraday only.

## Decision
- **The registry names the categories.** `CATEGORY_LABELS` (`app/indicators/registry.py`) gives each `Category` its
  UI name, in the order the UI lists them. `GET /indicators` sends it as `category_label`, and the learn index sends it
  for indicator pages (`null` for concepts). The frontend's own category list is removed; a registry entry without a
  label is refused when parsed. A new category needs no frontend change.
- **`opening_range` is `intraday_only`.** Its values were already NaN on daily bars; only the metadata changes (no
  version bump, no number changes). Its learn page's try-it widget now draws it on synthetic 1h bars.
- **Three columns** (`IndicatorsDialog`, built on the shared `SearchDialog`):
  - the groups: All, Favourites, Recently used, then the categories, each with its count;
  - the list: the name and short name over the one-line description, an "Intraday only" tag, a star;
  - the preview (`IndicatorPreview`): the name, the description, the chart, the default inputs, and Add to chart,
    Learn and Favourite.
- **The preview chart** (`IndicatorPreviewChart`) computes the indicator through `POST /indicators/compute` on the
  chart's last 120 bars (`ChartData.series`, published by `ChartArea`) with default inputs, and draws it with the
  learn pages' `MiniChart` (a `width` prop added). Only the indicator the highlight settles on is computed (200 ms),
  and only data of the highlighted indicator is drawn. It says why there is no chart instead: no chart open, an
  intraday-only indicator on a daily chart, an error. Below 760 px the preview is left out and the groups become a
  row over the list.
- **The keyboard as before:** "/" opens, typing filters, the arrows move, Enter adds. The list is also a tab stop:
  there, F stars the highlighted indicator, and any other printable key goes to the search box. The shortcuts help
  lists F.
- **Favourites and the last six added** (`indicatorPicksStore`, `chartlab.indicatorPicks`, v1, sanitized on load)
  are kept between visits; an indicator is noted as added in `addIndicator`.
- **Every visit opens on All:** a group left picked would hide what the user types next. A search that finds
  nothing in a group names the group.
- **The highlight follows its item by key** (`SearchDialog`): it stays on the indicator when the list changes around
  it; when the indicator leaves the list (a favourite taken off), the one now in its place is highlighted.

## Verified
- Backend: the labels and their order against `Category`, `opening_range` in the intraday set, the learn index's
  labels.
- Unit: the groups and counts, each section's list and order, the reset on open, an empty group's message, F and
  the star, the highlight kept in place, the preview's states (no chart, daily, error), Add and Learn, a full chart,
  the picks store's cap and sanitizer, a registry entry without a label refused, and quick arrow presses sending
  one compute request. In a bar replay the preview asks for no bar after the cursor: the bars `ChartArea`
  publishes are already cut there.
- E2E: all 41 listed, a group, the preview's chart, F, Add, and favourites and recents after a reload; the axe scan
  of the dialog waits for the preview's chart.
- `opening_range` on synthetic 1h bars through `/learn/lab` (offline): values on 399 of 400 bars.

## Consequences
- Each highlight that settles sends one compute request (cached for a minute per indicator and bars).
- The dialog is 980 px wide at most; on narrower windows it fills the width and drops the preview.

## Alternatives considered
- **Searching every category while a group is picked:** rejected; narrowing a group by typing is useful, and the
  dialog opens on All each time.
- **A preview from the chart's own instances:** an indicator not on the chart has none; the backend computes it.
