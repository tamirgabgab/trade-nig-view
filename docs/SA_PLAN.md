# Phase SA — Small additions (plan)

- Status: **planned 2026-12-18**, one round (SA1), the user's choice.
- Asked for by the user on 2026-12-18: of eight small proposals, the user picked six (1, 2, 3, 4, 5 and 8 below) and
  asked for them in one round. Proposals 6 (a weekly Telegram digest) and 7 (the chart's PNG kept with a journal
  record) stay out unless the user adds them.
- No existing number changes: no indicator, backtest, journal, Planner or paper-account value moves. Seasonality and
  the volume profile are new computations, each with the indicator harness (a golden scalar-loop model, directed and
  property tests, no look-ahead) and a learn page.

## The six additions

| # | Addition | Where |
|---|---|---|
| 1 | Recent symbols in symbol search | the search dialog, empty query |
| 2 | The next drawing in the style of the last, per tool, and a pinned default | drawing tools, Settings document |
| 3 | A note kept per symbol | legend, symbol card, watchlist icon; `app.db` table (schema version 3) |
| 4 | Export the calendar to `.ics` | Calendar tab |
| 5 | Seasonality of a symbol | Statistics tab |
| 8 | Volume profile: visible range, fixed range (a drawing), per session | the chart |

## Answers (2026-12-18, before SA1)

| # | Question | Answer |
|---|---|---|
| 1 | How the next drawing's style (colour, width, line style) is set | Both: the last style edited by hand on a tool's drawing is remembered for that tool, and a pinned default that does not change by itself. The pinned default already exists (DEF10's **Save as my default** in a drawing's settings), so SA1 adds the remembered style |
| 1b | Which wins when a tool has both (asked after finding DEF10's default) | The last used. A new **Use my default** forgets it, and the next drawing is drawn in my default (or the app's) |
| 2 | Where a symbol's note shows | The chart's legend, the symbol card and an icon on its watchlist row (the note in its tooltip). Claude does not read the notes (not offered to the chat, MCP or "This screen") |
| 3 | What the `.ics` file holds and how it is delivered | What the calendar shows now (its kinds and watchlist), from today to a year ahead, downloaded; no subscription address |
| 4 | Where the volume profile's volume per price comes from | The chart's own bars: each bar's volume spread evenly over its high to low range |
| 5 | Seasonality's cuts | Month of the year, day of the week, and the turn of the month (its last day and first three trading days against the rest) |
| 6 | Where seasonality shows | A section of the Statistics tab, on the open symbol |
| 7 | How careful the statistics are | Per cell: the mean, the share of positive returns, N and a 95% interval; a cell is marked "differs from zero" only after Holm's correction over every cell of the three cuts |
| 8 | Which volume profiles | All three: over the visible range (a chart toggle), over a fixed range (a drawing of two clicks), and one per session (intraday) |

## Defaults not asked (the user may change them)

- Recent symbols: ten, kept in the Settings document like the indicators' recent list, only symbols actually opened,
  with a Clear button.
- A symbol's note: one per symbol, up to 500 characters, with the date it was last changed.
- Volume profile: 24 rows, a 70% value area, the POC line, up and down volume by the bar's close against its open.
- Only a style edited by hand updates the last used style; drawings made by templates or by the chat's proposals do
  not. **Reset to app default** forgets the last used style too.
