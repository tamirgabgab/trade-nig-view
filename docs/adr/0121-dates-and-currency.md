# ADR 0121 — Settings › Dates & time and Currency (DEF2)

- Status: Accepted (2026-12-06). Round DEF2 of `docs/DEF_PLAN.md`; the user's answers are in "Answers
  (2026-12-06, before DEF2)". Builds on ADR 0079 (DD/MM/YYYY), ADR 0119 (the settings document) and ADR 0120
  (Settings › Numbers, the module-value pattern).

## Context
Dates were written one way (DD/MM/YYYY, ADR 0079), times on a 24-hour clock, calendars Sunday first, the chart's
crosshair by Lightweight Charts' own label ("20 Nov '26 16:30"), and money with ₪ or $ before the number. The time
zone sat in the `chart` section. The user asked for these as settings, display only, the backend's text alike.

## Decision
- **Two sections of the settings document** (`app/models/settings.py`), each default today's look:
  - `dates`: `format` (`dmy` default, `iso`, `mdy`, `named` "20 Nov 2026"), `clock` (`24h`, `12h`),
    `week_start` (`sunday`, `monday`), `seconds` (`clock` default: the bottom bar's clock only; `everywhere`:
    events' times too; `none`), `relative` (false), and `time_zone`, moved from `chart`;
  - `currency`: `shekel` (`₪`, `ILS`, `NIS`), `dollar` (`$`, `USD`), `place` (`before`, `after`).
- **Schema version 2.** `settings_v1_to_v2` moves a saved document's `chart.time_zone` to `dates.time_zone`
  (`DocumentStore` steps); the frontend's import does the same for a file exported before DEF2, and exports
  `schema_version: 2`. The store keeps its `timeZone` field; only the document's place changed.
- **The frontend.** `dateSettings.ts` holds the section as a module value set by `settingsStore` (as
  `formatNumber.ts` holds Numbers'); `formatDay`, `formatMonth`, `formatBarTime`, `formatClock`, `parseDay`,
  `parseMonth`, `maskDay`, `weekdays` and `monthCells` read it, so every caller follows without a change. A typed
  date is read by the format, and `YYYY-MM-DD` always (with ISO, eight digits are `YYYYMMDD`).
- **Seconds.** A bar of a seconds interval always shows its seconds (the user's answer). `clock`, the default,
  keeps today's look: the clock and an event off the minute show them; `everywhere` writes every event's
  seconds, `none` drops the clock's and the events'. Events (a fired alert, a headline, a practice save, an agent
  run, a reconciliation, a review) go through `EventTime`, which writes `formatEventTime` and, when relative,
  "3 min ago" up to a week (then the date), the full time on hover, refreshed each minute (no timer when
  absolute). Reviews' "Last review N days ago" stays as it was (the user's answer).
- **The chart.** `localization.timeFormatter` writes the crosshair's label by the format and the clock;
  `timeScale.tickMarkFormatter` writes only the time-of-day ticks by the clock and leaves the year, month and day
  ticks to Lightweight Charts (the axis stays short, the user's answer). `ChartEngine.refreshTimeLabels()`
  re-applies both when the section changes. The crosshair's default label changes from "20 Nov '26 16:30" to
  "20/11/2026 16:30".
- **Currency.** `format(value, 'money', { currency })` maps a shekel (₪, ILS, NIS) or a dollar ($, USD) to the set
  sign; a code is spaced from the number (ILS 1,234.00), a sign is not; `after` writes "1,234.00 ₪". The minus
  stays first and brackets go around both. `app.display.fmt` does the same, from the same value set on save; 7
  currency vectors join `formatVectors.json` (an optional `currency` key), passed by both sides.
- **The dialog.** Two sections, **Dates & time** (with Time zone, moved from Chart) and **Currency**, each with a
  preview at its top, Reset section and lines in the search index. Their selects share `SettingChoice` with
  Numbers.

## Consequences
- The backtest's day-by-day squares (`DayCalendar`) follow the week start when they have seven rows (a coin's
  weekend sessions); a five-row week (Monday to Friday) has no Sunday and stays Monday first. A coin's squares
  are Sunday first by default, as the calendars are.
- Text the backend already stored keeps the sign it was written with.
- Dates inside the backend's text stay ISO and are rewritten by `datesIn` where the frontend shows them.

## Alternatives considered
- **The axis' day and month ticks by the format:** long labels crowd the axis; the crosshair carries the full date.
- **Relative times everywhere:** a bar's time is a place on the chart, not an age; only events are relative.
- **€, £ and a home currency now:** moved to DEF5 with the symbols' own currencies (the user's answer).
