# ADR 0322 — The phone's chart, alerts, calendar and markets

- Status: Accepted (2027-01-01)
- Round: PH3 of Phase PH ([PH_PLAN.md](../PH_PLAN.md)), on ADR 0321 (the phone's app), 0320 (the door), 0085 (the charts' grid) and 0084 (Markets).
  `app.db` stays at version 21. No new library.

## Context
PH2 made the frame, Today and the portfolio for a finger. The chart, Alerts, Calendar and Markets only fitted the screen: a rail took 48 of 360 px, the
legend five lines, the month's texts were cut to "US…", and the sector map drew some 200 tiles.

The user's decisions (2027-01-01): a chart of the phone's own; a short list of indicators, each by a tap; held sideways, the chart has the whole
screen; in Markets the movers, the sectors, the news, then breadth and macro.

## Decisions
### 1. A chart of its own
- The phone neither reads nor writes a layout. At each opening its chart is one chart of candles with the volume and what was turned on there; the
  symbol, the interval and the indicators are the phone's last ones, in its own browser. The chart itself is the same component and the same engine.
- Six indicators: EMA 20, EMA 50, SMA 200, Bollinger Bands, RSI and MACD. They are computed by the server as on the computer (one implementation). RSI
  and MACD share the one pane under the price: a second would leave the bars a third of a phone's height.
- The layouts, the screener's columns and the corporate actions left the door's list, as no page of the phone asks for them. The tax
  brackets joined it: without them the phone's net worth left the Planner's apartment out. 70 `GET`s and five `POST`s.

### 2. A finger on the chart
- One finger moves the chart, two zoom, a long press shows the crosshair and that bar's numbers, and a tap ends it: the chart library's own gestures.
  The right-click menu, which Android opens on a long press, does not open.
- Drawings are shown and cannot be moved. Without that a finger that starts on a rectangle moved the rectangle and not the chart (the walkthrough's
  test fails without the lock).
- The legend is the one a small chart of a grid has: one line, and two while a bar is read.
- Held sideways, the rows above and below are hidden and the chart has the whole screen. Other pages do not change.

### 3. No side panel
- The rail is gone. A watchlist and a symbol's news open as a sheet from the bottom, which Back closes; the watchlists are read there and changed on
  the computer. The news is its headlines alone: what came before unusual news, the next earnings' date and "seen" ask for what the phone may not.
  Another tab that a link asks for says that it is on the computer.
- A finger on the price axis stretches it, and the row under the chart has no "fit" button, so another symbol, interval or range fits it again.
- The chart library's attribution stays on the chart's page (ADR 0101): at the end of the row of ranges.

### 4. Alerts, Calendar and Markets
- **Alerts** is a page of the phone alone (`#/alerts`; the computer has its panel): what rang, the newest first, then the state of each alert and
  watcher. A line says what the computer's log says, from one component. A link to the alerts goes there at once, so Back returns to where the
  link was; a message about a symbol opens its chart.
- **Calendar** opens on the agenda from today, its filters folded; Month is a tap away and has the days before. An event
  tapped on the chart opens Month, as it may be behind.
- **Markets** has a list of sectors in place of the map: each by its index, the best first, and its stocks by a tap. On the day a stock that is
  behind its market's session has no value, by the map's own rule.

## Checked
- With fingers as Android sends them: the long press, moving and zooming; a drawing that is the same in `app.db` after a finger dragged over it.
- At 360, 390 and 412 px the four views have nothing wider than the screen and no target under 48 px, and pass the accessibility rules.
- The computer's layouts are the same before and after the phone's chart was changed, and on the computer `#/alerts` is no page.
- **Not checked here:** the gestures in a hand, and Android's own Back gesture from the screen's edge over the chart. Those are the demo's steps.

## Left out
Extended hours, the % and log scales, comparing symbols and a date to go to: each can join if it is missed.
