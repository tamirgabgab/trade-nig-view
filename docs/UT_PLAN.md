# Phase UT — Using the screen: home, notifications, the side panel, page charts (plan)

- Status: **planned 2026-12-18.** Not started; its place after or between XY10 to XY17 is the user's call (AB5, XY8 and XY9 are done).
- Asked for by the user on 2026-12-18: a broad look at how ChartLab looks and works, then nine of twelve proposals
  picked by the user (1, 2, 3, 4, 6, 7, 8, 10, 11) as "Phase UT". The proposals left out (5 workspaces, 9 the wide
  screen, 12 a focus mode) stay outside the phase, unless the user adds them.
- The review behind the proposals: the guide's screenshots (1280 px, dark) and the app run on the E2E data at
  1920 × 1080 in the dark and the light themes. The empty Sectors, Markets and Ranking pages there are the fixture's
  four stocks, not findings. What stands: information spread over eight views and 18 side-panel tabs, a 360 px side
  panel too narrow for tables and for the Strategy workspace, messages that vanish after five seconds and are kept
  nowhere, and page charts that behave each its own way.
- Presentation only: **no number moves**, no indicator, statistic or backtest changes; every rule of
  `.ux-profile.md` holds (no glass, gradients on controls or decorative motion, one accent, nothing above 20 px in
  the chrome).

## The nine picks, mapped to rounds
| # | The proposal | Round |
|---|---|---|
| 11 | Polish of what exists: the defects found in the review | UT1 |
| 3 | The right rail with names, and the tabs you pin | UT2 |
| 10 | Transitions between views and of the side panel | UT2 |
| 4 | A wide side panel, and two tabs in it at once | UT3 |
| 2 | A notification centre: every message kept, with a link to where it happened | UT4 |
| 1 | A Today view: what changed in your own things since the last look | UT5 |
| 7 | One kit for the page charts: axis, hover readout, crosshair, zoom, PNG | UT6 |
| 8 | The Planner's results as a story: a sentence, the chart, then the numbers | UT7 |
| 6 | A navigator under the chart: the whole history, the visible window as a box to drag | UT8 |

## What ChartLab already has (built on, not rebuilt)
- **Primitives:** `Kpi`, `KpiStrip`, `Notice`, `EmptyState`, `Skeleton`, `SegmentedControl`, `Tabs`, `IconButton`,
  `ModalShell`, `ResizeHandle` (the side panel's width), `GridSplitter` (the chart grid), `Toast`.
- **The shell:** `ViewSwitch` (chart, markets, sectors, planner, agents, calendar, screener, board), `RightSidebar`
  (the rail in groups Market, Analysis, Strategy, Data, Learn, Pages; one side panel at a time), `MoreMenu`, the
  command palette, hash routes (`routes.ts`, UX9), `useBackCloses`.
- **Messages:** toasts (Settings › General › Messages stay), the alerts' log of firings (`AlertsPanel`), NT1's
  outbox to Telegram (ADR 0162), NT4's check-ins, the paper accounts' journal, background jobs (`app/api/jobs.py`).
- **The live board** (NT6, ADR 0169): watchers and their distance to firing. Today does not repeat it; it links to it.
- **Page charts:** `EquityChart` (backtest, paper accounts), XY1's underwater and rolling charts, the Planner's
  `PlannerLeadChart`, `PlannerBandChart`, `PlannerWorthChart`, `PlannerWithdrawChart`, `MacroChart`,
  `FrontierChart`, `RotationChart`, `LineChart` (research).
- **The chart:** `ChartEngine` is the only importer of `lightweight-charts`; visible range and sync (`syncTime.ts`,
  `visibleRange.ts`, `chartSync.ts`).
- **Motion tokens:** `--duration-fast`, `--duration-base`, `--duration-exit`; reduced motion sets them to 0.

## Rules for every round
- One round per session; the start and end of a round as in `CLAUDE.md §9` (plan in Hebrew, failing tests first, the
  cleanup pipeline, the changed area's tests, HANDOFF, fetch and merge `origin/main`, push to `main`, CI green with
  Windows, the demo to HANDOFF's "דמו שממתין לסוף").
- **No number moves.** A round that finds a wrong number reports it to the user; it does not fix it inside UT.
- **Numbers on screen** only through `format(value, kind)` / `app.display.fmt` (ADR 0105, 0120).
- **`.ux-profile.md` holds.** Motion only answers a user action or a price change; `prefers-reduced-motion` turns
  it off. A round that needs a rule of the profile changed asks the user first and records it in the profile.
- **No new dependency** unless the user approves it (each round says if it might need one; none is planned).
- **Viewports:** every round checks 1280 × 800 and 960 px in both the dark and the light themes (`ux-audit`), and
  1920 × 1080 where the round is about width.
- **The user guide follows the UI:** every new control gets its line in `docs/guide/<chapter>.md` and its entry in
  `controls.json`; the screenshots it changed are retaken (`scripts/guide-shots`).
- **Performance:** a screen answers within 200 ms from cache; nothing new runs on the chart's render path per bar.
- `schema.ts` and `openapi.json` only through `./scripts/gen-api.sh`; an ADR per round whose design is new (the next
  free number at the time: a parallel session may take numbers). A table added to `app.db` goes through AB3's
  migrations (ADR 0176).

## Rounds at a glance
| Round | Theme | Size | Needs |
|---|---|---|---|
| UT1 | Polish: the review's defects | S–M | — |
| UT2 | The rail with names and pins; transitions | M | — |
| UT3 | The wide and split side panel | M–L | UT2 (the rail's state) |
| UT4 | The notification centre | M | — |
| UT5 | The Today view | M | UT4 |
| UT6 | One kit for the page charts | M | UT1 (the clipped axis) |
| UT7 | The Planner's results as a story | S–M | UT6 optional |
| UT8 | The navigator under the chart | M | — |
| UT9 | The close: a review of the phase, the guide, one demo | S | all |

## Rounds

### UT1 — Polish: the review's defects
Each defect is reproduced first by a test that fails (an E2E check of the box's size, the text's overflow or the
element's position, or a unit test), then fixed. Found in the review (the guide's screenshots of 2026-12-13 to
2026-12-17 and the app at 1920 × 1080):
- **KPI cards wrap to three lines:** "+ / ₪665,803.54 / (+665.80%)" (Agents › Accounts), "97.00% of / the 100 /
  worlds" (Planner › Withdraw). A card keeps its value on one line: the change goes to its own line, the value's
  size steps down to fit (20 → 16 px), a long label moves to the caption.
- **Page charts cut their axis labels on the left:** "500,000.00" and "100,000.00" lose their first digits
  (Agents › Accounts, the backtest results). The axis takes the width of its widest label.
- **The Strategy panel:** its tabs wrap ("Ideas" alone on a second line); "Show signals on the chart" and "Hide
  trades on the chart" overflow their buttons; the Research block breaks into a label and a narrow column; the
  results' header is cut ("AAPL · 1D · 6500 bars · 0...").
- **The Lessons table** (Trade plan › Journal): its last column is cut ("Withc"); a rate with its interval wraps to
  three lines. The interval goes under the rate on one line; the table scrolls sideways with a sticky first column.
- **The right rail at 800 px high** has more icons than height: the last one sits on the bottom bar's "Charts by
  TradingView" link (the attribution must stay readable, ADR 0101).
- **Settings:** the list of 19 sections is cut at the bottom ("My defaults") with nothing that says there is more.
- **The Watchlist** leaves an empty gap between Day's change and the symbol card in a tall window.
- **Empty pages** (Agents › Ranking before a run, Paper agents with none) show one line of text on a whole screen;
  they take `EmptyState` with its way on.
- Out of scope: new controls (no guide change expected beyond the screenshots).

### UT2 — The rail with names and pins; transitions
- **Names:** a button at the rail's foot opens it to icons with names (about 180 px) and closes it back to icons;
  remembered. Open or closed, each group has its heading (Market, Analysis, Strategy, Data, Learn, Pages).
- **Pins:** Settings › General › "Side panel tabs" (and a right-click on the rail) chooses which tabs the rail shows;
  the rest are under one "More tabs" button at its foot, which never leaves the screen at 800 px. Every tab stays
  reachable from the palette and its keyboard shortcut.
- **Transitions:** a cross-fade between views, `--duration-fast`, with the View Transitions API where the browser has
  it and none where it does not (no dependency); the side panel slides in at `--duration-base` and out at
  `--duration-exit`. Reduced motion: none. Nothing moves on its own.
- **Tests:** the rail's state across a reload, the pins' order, the "More tabs" menu, the rail at 1280 × 800 and
  960 × 700 without overflow, the reduced-motion path, the a11y spec.

### UT3 — The wide and split side panel
- **Wide:** a button in the side panel's header widens it to half the window (the handle still drags it); the chart
  narrows, never covered; remembered per tab, so Strategy may open wide and Watchlist narrow.
- **Split:** "Open below" on a tab's header (or a rail button with Shift) shows a second tab under the first, with a
  draggable line between them; e.g. Desk over Odds, Trade plan over Watchlist. At most two.
- **Layouts that use the width:** Strategy (the Build form beside its results), Trade plan's Journal and Lessons,
  the Leaderboard and the Scan results lay out in two columns when the panel is wide.
- **Prepares XY8:** the chat panel of XY8 is a side-panel tab, so it can sit under the chart's tab.
- **Tests:** the widths remembered, the two-tab split and its line, Back and Esc, the grid of four charts beside a
  wide panel, 1280 and 1920. May split into UT3a (wide) and UT3b (split) if it grows past one session.

### UT4 — The notification centre
- **What:** a bell in the top bar with the count of unread messages; its panel lists every message, newest first:
  alerts and watchers that fired, NT4's check-ins, paper fills and an account's kill switch, background jobs done or
  failed (backfill, screener, research), data problems, errors. Each with its time, its source and a link to where
  it happened (the chart at the bar, the account, the job, the watcher).
- **Kept:** on the backend (survives a restart and is the same in two windows), in `app.db` through AB3's
  migrations, read beside NT1's outbox where a message went to Telegram too; kept for a number of days (a setting).
- **Actions:** read, read all, filter by kind, clear; a toast still shows as today, and its message stays in the
  centre after it goes.
- **Tests:** each kind written once, the unread count, two windows, the retention, Telegram's outbox unchanged.

### UT5 — The Today view
- **What** (also proposal 25 of `NEXT_PHASE_RESEARCH.md`): a new view, what changed in your own things since the
  last look: alerts and watchers that fired and the check-ins (from UT4), paper fills and each account's day, journal
  decisions that closed, today's and tomorrow's calendar for your watchlists (earnings, dividends, half days, Bank of
  Israel), NT7's proposals that wait, data problems, the watchlist's movers. Each block links to its place; the live
  board (NT6) is linked, not repeated.
- **Pulled, never pushed:** nothing is sent; PHASE5_PLAN's answer 39 ("no periodic summaries") stands.
- **Since the last look:** the time Today was last opened (kept on the backend); "Mark all as seen".
- **The view switch** has eight views today; Today is the ninth (its place, and whether it is the start-up view, is
  asked before the round).
- **Tests:** each block on the E2E data, the "since" boundary, the empty day, 200 ms from cache.

### UT6 — One kit for the page charts
- **One component** for the charts outside the main chart: the axis takes its widest label (UT1's fix becomes the
  kit's), one hover readout line (date and every series' value through `format`), a crosshair, wheel or drag to zoom
  with "Reset", and "Download PNG".
- **Moved onto it:** `EquityChart` and XY1's underwater and rolling charts, the Planner's lead, band, worth and
  withdraw charts, `MacroChart`, `LineChart`; `FrontierChart` and `RotationChart` take the axis and the readout where
  they fit (the list is confirmed before the round).
- **No number moves:** the series are the same arrays; a snapshot test per chart that its points are unchanged.
- **Tests:** the readout's values against the data, zoom and reset, the PNG, both themes.

### UT7 — The Planner's results as a story
- **The order:** one sentence that answers the tab's question from the run's own values ("₪2,000 a month, rising
  with the CPI, lasted 10 years in 97 of the 100 worlds"), then the lead chart, then the cards and the tables.
- **The assumptions:** the amber paragraphs (five on Withdraw) fold into one "Assumptions (5)" notice, open on the
  first run and closed after; a warning that is about this run (data missing, a date moved) stays open and amber.
- **Every Planner tab** (Market, Apartment, Compare, Withdraw, Equity), each with its sentence.
- **Tests:** each tab's sentence against its numbers, the notice's state, the existing Planner tests unchanged.

### UT8 — The navigator under the chart
- **What:** a thin strip under the time axis with the symbol's whole loaded history as a line of closes, the visible
  window as a box: drag it to move, drag its edges to zoom, click elsewhere to jump. It follows the chart's zoom and
  scroll, and replay's cursor.
- **Where:** through `ChartEngine` only; one per chart, hidden on a grid's small charts; on or off in Settings › Chart.
- **Tests:** the box against the visible range both ways, a grid of four synced charts, replay, intraday and daily.

### UT9 — The close
- A combined `code-review` at `high` over the phase, an `ux-audit` at 1280 and 960 in both themes, the guide's
  chapters and `controls.json` checked, every screenshot the phase changed retaken, one demo in the order of the
  screens.

## Answers (2026-12-18, before UT1)
| Question | Answer |
|---|---|
| When | Now: the user said to start UT1. XY8 and XY9 (the chat panel) landed on `main` the same day from another session, so UT3's side panel takes the chat panel as one more tab. |
| A KPI value too wide for one line | Steps down one tier and stays on one line: 16px values (boxed or plain) to 14px, the lead's 24px to 16px; the Planner's 24px cards to 16px. A change or a count moves to its own small line under the value. |
| The Strategy panel's tabs | One row that scrolls sideways, the active tab scrolled into view. |
| The Settings list taller than the window | It scrolls as it does; a thin shadow at its bottom edge says more is below. |
| The rail at 1280×800 | The minimum now: it scrolls inside its height and never covers the bottom bar; names and pins in UT2. |

## Answers (2026-12-18, before UT2)
| Question | Answer |
|---|---|
| The rail at first start | Closed, icons only; a button at its foot opens the names (about 180 px, the chart narrows beside it); the choice is kept. |
| Pinned by default | Seven tabs: Watchlist, Data window, Alerts, Trade plan, Strategy, News, Claude chat; the rest under More tabs. |
| Learn and the page buttons | One mechanism for every rail button: Learn and Calendar pinned by default, Screener and Watch board under More (they are also in the view switch and Ctrl+K). |
| Motion | Views cross-fade at `--duration-fast`. The docked side panel's width changes at once (the chart redraws once) and its content slides in; the floating panel keeps its slide. None under reduced motion. |

## Answers (2026-12-18, before UT3)
| Question | Answer |
|---|---|
| Wide by default | Strategy only (half the window); every other tab starts at the width the panel had (320 px or as dragged). Each tab keeps its own width once widened or dragged. |
| The split | At most two tabs, one under the other with a line between them; "Open below" in the panel's header (a menu of the tabs) or Shift+click on a rail button. A third tab replaces the lower one. |
| Where it is kept | In the browser, as the width is today (a size belongs to the screen); nothing in the settings document. |
| Scope | Everything in one round (wide, the split, the two-column layouts); split into UT3a and UT3b only if it runs past one session. |

## Answers (2026-12-18, before UT4)
| Question | Answer |
|---|---|
| The kinds kept | Every event the backend reports (alerts and watchers that fired, NT4's follow-ups, a paper account's notes and kill switch, a failed backup, background jobs), plus every error toast and every toast with Undo or Show. Trivial toasts ("Copied", "Saved as my default") stay out. |
| How long | 30 days by default, a setting in Settings › Notifications; older messages are deleted in the background. |
| Where | On the backend, a new table in `app.db` (a migration from version 3 to 4, AB3), so it holds what happened with the browser closed and is the same in two windows. |
| The channels | Always kept, no switch: the centre is the history, not a channel that rings, so Settings › Notifications' per-kind channels (app, sound, browser, Telegram) do not gate it. |

## Answers (2026-12-19, before UT5)
| Question | Answer |
|---|---|
| Today's place | A page of the rail (first in its Pages group, beside Calendar, Watch board and Portfolio) and in Ctrl+K; not in the view switch, which keeps its width and Alt+Shift+1–9. |
| The start-up view | Today joins Settings › General › Start view as a choice; the default stays as it is. |
| The blocks | The seven of the plan and the real portfolio: what fired and the follow-ups, the paper accounts, the journal's closed decisions, today's and tomorrow's calendar, NT7's waiting proposals, data problems, the watchlist's movers, and the ledger's new transactions and its holdings' day (on the page only: no Claude tool reads it, ADR 0190). |
| "Since the last look" | Moves only on Mark all as seen; opening, leaving or reloading Today marks nothing. Kept on the backend, in the settings document. |

## Answers (2026-12-19, before UT6)
| Question | Answer |
|---|---|
| Zoom | Yes, with Reset: a drag across the plot zooms the time axis to that range and the wheel zooms around the pointer, on the time charts only (not Frontier or Rotation). The wheel zooms with Ctrl (or ⌘) held, so a plain wheel still scrolls a page of stacked charts; the value axis fits the visible range. |
| The charts | The original list and the other time charts: Equity (with its underwater strip, and so XY13's performance), Rolling, the Planner's five, Macro, Line and Rolling Sharpe; Frontier and Rotation take the axis and the readout only. Compare, Distribution, Reliability and the volatility cone stay as they are. |
| The readout | A fixed line above the plot (the main chart's pattern), never a tooltip over the lines. |
| The PNG | The chart with its title and its legend, in the current theme. |

## Answers (2026-12-19, before UT7)
| Question | Answer |
|---|---|
| The assumptions | Open on a tab's first run, folded from its second; the "seen" is kept in Settings, so after a restart they stay folded. A click opens them any time. |
| Telling them apart | A separate field from the backend: every Planner response carries `assumptions` beside `warnings`, each source classed once in the backend and tested there; the numbers do not change. |
| The sentence's amount | Real (today's shekels) with the nominal in brackets when the CPI is used; nominal alone when it is not. |
| Which results | Every result with a lead chart, on all five tabs: the history run, Study and Simulation (Market and Withdraw), Equity's Worlds and Withdraw's Retire. |

## Answers (2026-12-19, before UT8)
| Question | Answer |
|---|---|
| On by default | On, about 40 px under the main chart; Settings › Chart turns it off. |
| The whole history | The bars loaded: dragging the box to the left edge loads older history through the chart's own loading, and the strip grows. Nothing is fetched up front. |
| Replay | The strip ends at the cursor, as the chart does: no bar after it is drawn, and it grows as the replay steps. |
| What it shows | The line of closes, the box with handles at its edges, and a small date beside each edge of the box while it is dragged or hovered. |

## Questions still open (each asked before its round)
1. ~~**When**~~: answered above.
2. ~~**UT2**~~: answered above.
3. ~~**UT3**~~: answered above.
4. ~~**UT4**~~: answered above.
5. ~~**UT5**~~: answered above.
6. ~~**UT6**~~: answered above.
7. ~~**UT7**~~: answered above.
8. ~~**UT8**~~: answered above.
