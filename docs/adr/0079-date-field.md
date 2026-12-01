# ADR 0079 — Dates as DD/MM/YYYY, and one date field with a calendar

- Status: Accepted (2026-12-01)

## Context
The date inputs were the browser's native `<input type="date">`, whose order follows the browser's locale: the user
saw MM/DD/YYYY. Dates shown as text were ISO (`2021-01-05`). The user asked (2026-12-01, mid-session, before G7) for
day / month / year everywhere and for a date field that can be typed or picked from a small calendar offering only
the possible dates. Their answers (recorded in `docs/DESIGN_PLAN.md`): now; typing plus a calendar button; a month
select and a year select in the calendar; trading days on the fields that read data, every day on the Planner's, and
the dates shown as text too.

## Decision
- **One field, `DateField`**, for every date input (the Strategy tab's From / To, the shuffled copy's range, the
  synthetic symbol's first date, every Planner date). It is a text box in DD/MM/YYYY plus a button that opens the
  app's `DatePicker` (its month and year selects) floating under the field.
  - D/M/YYYY, dots, dashes and eight digits are accepted, and so is a pasted ISO date (`parseDay`, `maskDay`).
  - The slashes are added while typing, and a `/` typed right after one the field added is dropped (`12//` stays
    `12/`).
  - What is typed is taken on Enter or on blur. A date that is not a date (31/02), is outside the field's range, or
    is not offered is not taken: the field is marked (`aria-invalid`) and says why beside it (`role="alert"`), and
    the message clears on the next keystroke. Escape undoes the typing.
  - In a form, Enter takes the date and then sends the form, as the native date input did (`flushSync`, so the
    form's `onSubmit` reads the new date). While a typed date is refused the form is not sent: it would go with the
    date shown before the typing. The field holds it back with a `submit` listener on its form and takes the focus.
  - An optional field can be emptied (the strategy's From / To, the Planner's Compare starts, the date bought).
  - The calendar, and a typed date, are limited to the days the field offers:
    - the symbol's daily bars on the fields that read data (`useTradingDays`: one request of the symbol's whole
      daily history, cached per symbol);
    - weekdays on the synthetic first date, which are its generator's days;
    - every day from the minimum to the maximum on the Planner (one list of about 55,000 days, built once for every
      Planner field).
  - A symbol's days are kept limited by the field's minimum and maximum, so the calendar never offers a day the
    field refuses when typed. A symbol's days are fetched again after an hour, for a session left open overnight.
  - The calendar opens on the field's date; an empty field opens on today (the nearest day offered), not at the end
    of its range.
  - The value stays ISO: the stores, the comparisons and every request are unchanged.
- **This replaces a native control,** an exception to "native controls are styled, not replaced" (G0), made by the
  user: the native date input cannot be told to show DD/MM/YYYY.
- **Dates shown as text** read DD/MM/YYYY through `datesIn` (`calendar.ts`). It is applied where the text is shown:
  - the frontend's own sentences, titles, tooltips, table cells and chart labels;
  - the backend's sentences (the research summary, an idea's text, the saved strategy's description, the tax
    presets' notes, the Planner's "before" lines);
  - the backend's error messages, in `ApiError`.
  - Dates written in words ("Mon 24 Dec 2001") stay as they are. So does a command the user copies
    (`collect-intraday.ps1 -Backfill 2016-01-01`), and so does what the frontend sends or compares.
- No number changes: no backend file is in the diff.

## Verified
- Unit: `parseDay`, `maskDay` (a typed slash too) and `daysBetween`; `DateField`: typing, the three refusals,
  Escape, an optional field emptied, the calendar's offered days within the minimum and maximum, a pick, an empty
  field's calendar on today, Enter sending its form, and a refused date holding its form back. The panels' tests read the new text.
- E2E: the specs type the dates as DD/MM/YYYY and read the shown dates. The axe scan covers the open calendar and a
  field's error.
- A sweep of every E2E screen for a shown `YYYY-MM-DD` (text, `title` and `aria-label`) found none left outside the
  exceptions above.

## Consequences
- Every date reads the same way in the app; the native date picker is gone.
- A data field's calendar needs the symbol's daily bars. Until they load, the calendar offers every day of the range,
  and a typed day is checked against the range only.

## Alternatives considered
- **A `lang` attribute on the native input:** Chromium follows the browser's locale, not the element's.
- **Converting dates as the responses are parsed:** rejected. The frontend compares and sends these values as ISO.
