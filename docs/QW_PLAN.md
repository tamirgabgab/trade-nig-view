# Phase QW — Gains in your colours, alerts on the chart, a portfolio that opens on its number (plan)

- Status: **done (2026-12-24), the demo waiting for the user** ([QW_REVIEW.md](QW_REVIEW.md)): QW1 (ADR 0248) and QW2 (ADR 0249) done together in one session (2026-12-24, the user's
  request), QW3 (ADR 0251, 2026-12-24), QW4 (ADR 0253, 2026-12-24), QW5 (ADR 0254,
  2026-12-24), QW6 (ADR 0257, 2026-12-24), QW7, the close (2026-12-24).
- Asked for by the user on 2026-12-24: every fix (1 to 10) and every addition (A1 to A9) of the third UX/UI review, in
  one new phase, and one more: the colours of gains and losses, green and red by default, replaceable in Settings by
  any two colours.
- **No calculated number moves.** The phase changes how values are shown, plus one new way to change an alert's level
  (dragging it).
- The review ran the app itself on the E2E data with a sample ledger. What only real data can show is in
  [Left out](#left-out).

## The findings and the proposals
Severity: H high, M medium, L low.

| # | What is wrong | Where | Severity | Round |
|---|---|---|---|---|
| 1 | The snapshot button is cut by the window's edge, by up to 29 px, at widths 1440 to 1460 and 1500 to 1520: just above the CSS steps at 1439 and 1499 px | The chart's top bar | M | QW2 |
| 2 | When the server does not answer: "Failed to fetch", no explanation, no Retry. Portfolio shows empty tables, as if nothing were held | Markets, Sectors, Agents; Portfolio | H | QW2; QW4 |
| 3 | No headline: value, day's change and total gain are missing at the top; no total row; gains without colour | Portfolio › Holdings | H | QW4 |
| 4 | Numbers aligned left: 0 of 57 number cells right-aligned in Portfolio, 0 of 24 in the Screener | Screener; Portfolio | M | QW2; QW4 |
| 5 | Selects 40 px high and without an arrow: `.input` of `ModalShell.module.css`, made for a search field, is used on `<select>` | Portfolio and its dialogs | M | QW4 |
| 6 | Dates as `2026-11-20`, and three forms with the browser's own date field, ignore Settings › Dates & time | Create alert; Portfolio, its transaction and prices dialogs | M | QW2; QW4 |
| 7 | The tabs have no address: no link to a tab, no Back between tabs | Portfolio | L | QW4 |
| 8 | The page jumps while it loads (layout shift 0.19 to 0.33; good is under 0.1) | Sectors › Map, Markets; Portfolio | M | QW2; QW4 |
| 9 | 11 orange "Missing" badges, also on steps that only wait for the plan | Desk | L | QW2 |
| 10 | "the strategy fills ¼…", a backtest's text, beside the portfolio's charts | Performance, Net worth | L | QW4 |

| # | Addition | Round |
|---|---|---|
| A0 | **Gain and loss colours of your own**, and every change in percent coloured on every screen | QW1 (Portfolio's tables: QW4) |
| A1 | **Alerts on the chart:** a line for each price alert, dragged to change it; "Create alert at 22.25" on a right-click | QW3 |
| A2 | **Hide amounts** with one key, for a shared screen or a picture | QW5 |
| A3 | **A quick look at a symbol:** a card on hover in a list: small chart, change, next event | QW6 |
| A4 | **The portfolio's map:** squares by weight, coloured by the day's change | QW5 |
| A5 | **Allocation as bars** with a mark at the target | QW5 |
| A6 | **A market strip** in the pages' top bar: SPX, BTC, ₪/$ | QW6 |
| A7 | **The day's total in Today:** how much the whole portfolio moved | QW5 |
| A8 | **Holdings sorted by a column, and its columns chosen** | QW4 |
| A9 | **The interval from the keyboard:** a comma, then `15` or `4h` | QW6 |

## Rounds
The model is the one recommended for the round's session, as in [RM_PLAN.md](RM_PLAN.md): **Opus** where something new
is designed and a mistake is costly (colours that must stay readable in eight themes, dragging on the canvas, money
arithmetic, an amount that must not leak), **Sonnet** where the parts exist and the round puts them together.

| Round | What | Main risk | Model | Effort | Size | Needs |
|---|---|---|---|---|---|---|
| QW1 | **Gain and loss colours** (A0): two colours of your own in Settings, and every change in percent coloured | A picked colour that cannot be read on some theme | Opus | high | M | — |
| QW2 | **Fixes across the app** (1, 2, 4, 6, 8, 9), outside Portfolio | The layout shift has more than one cause; each is measured before it is fixed | Sonnet | high | M | — |
| QW3 | **Alerts on the chart** (A1) | Dragging must not fight the drawings, the price axis or a pan; a slip must not change an alert unseen | Opus | high | L | — |
| QW4 | **The portfolio's face** (2 to 8 and 10 in Portfolio, A8, QW1's colours) | The portfolio's day change does not exist yet and needs a definition: trades of the day, two currencies, a carried price | Opus | high | L | RM11, QW1 |
| QW5 | **The portfolio seen, and private** (A2, A4, A5, A7) | An amount that leaks: an axis, a tooltip, a toast, a picture, the window's title | Opus | high | L | QW4 |
| QW6 | **Quick look and keys** (A3, A6, A9) | Cards that open when nobody asked; a request for each row passed over | Sonnet | high | M | QW1 |
| QW7 | **The close**: the guide and its pictures, the look matrix before and after, a review of the phase, one demo | — | Sonnet | medium | S | all |

**Order:** QW1, QW2, QW3, then QW4 once RM11 is closed, QW5, QW6, QW7. RM11 works on the Portfolio page now, so
nothing before QW4 touches `frontend/src/portfolio`. If RM11 is late, QW6 goes before QW4. QW2 and QW3 can run side by
side in two sessions if QW3 leaves the alert form's date field to QW2.

Each round takes its ADR and demo step numbers when it starts, from `HANDOFF.md`. On 2026-12-24 ADR 0246 and steps
1955 to 1970 are LK16's, ADR 0247 and steps 1971 to 1990 are RM11's; the next free are ADR 0248 and step 1991.

## QW1 — gain and loss colours
**Today:** Settings › Appearance › Gain and loss colors has three pairs: Green up, red down (the default), Red up, green
down, and Blue up, orange down (DEF3, ADR 0123). Settings › Numbers › Color gains and losses turns the colour off. The
watchlist, the legend, Markets, the cards and the runs' tables are coloured, and Sectors' returns have a coloured cell
behind the number; the changes in Today, the Screener and Portfolio are plain text.

- **A fourth choice, My colors:** two colour fields, **Gains** and **Losses**, with **Reset colors**. They start at
  green and red. The default stays Green up, red down, so nothing changes for whoever does not touch it.
- **Always readable:** as text, the picked colour is lightened or darkened, at the same hue, until it passes 4.5:1 on every surface of the theme on screen (7:1 on High contrast). Behind a number (the
  heatmap's tiles, Sectors' cells) the tint is weakened until the number on it passes 4.5:1. All of it is computed when
  the colour or the theme changes.
- **A preview** beside the fields: +1.23% and −1.23% as they will look. When the two colours are hard to tell apart, a
  line says so; it does not block.
- **Every change is coloured by the rule that exists** (`data-dir` in `global.css`, `--color-gain-text` and
  `--color-loss-text`), not by a new one per screen: Today, the Screener, and any other table where the round finds a
  signed change without a colour. The sign stays, except where Settings › Numbers already drops it ("Red only").
- **Not coloured:** a percent that is not a gain or a loss: a weight, a volatility, a probability, a tax rate, a fee.
- **Errors, the Danger button, warnings and the connection's dot keep their own colours**, whatever is picked. **Terminal
  mode** on Amber terminal keeps its amber candles (ADR 0239); the numbers there take My colors, as they take the pairs.
- **Backend:** `pnl` gains the value `my_colors`, and `appearance` two hex fields with defaults: no migration, as with
  Follow Windows' fields (ADR 0229), and settings saved before the round read as before (a test on a saved document).
- **Tests:** the shade against every theme for a set of hard colours (black, white, yellow, navy); with My colors on,
  every element that takes the gain and loss tokens shows the picked pair; `digits.spec.ts` as today.
- `.ux-profile.md` gains the choice.

**Answers (2026-12-24, before QW1):**
1. Percents and amounts in money both take the colours.
2. **The candles and the volume do not take My colors:** they stay green and red (or the candle colours set under
   Settings › Chart). My colors is for numbers, tables, cards and tinted cells; what a chart draws keeps its colours. The
   three pairs move everything together, as before.
3. A zero change stays in the text colour, and Correlation stays as chosen, with a line when it is close to My colors.
4. RM11 is closed, so Portfolio's gains and losses are coloured in this round and not in QW4.

## QW2 — fixes across the app
- **1, the top bar:** at every width from 1280 to 1920 no button passes the window's edge, with a long layout name too.
  One E2E test goes through the widths, the three CSS steps (1439, 1499, 1679) and one pixel above each.
- **2, no answer from the server:** one state for all pages, in the shared page state: what happened in words
  ("ChartLab's server does not answer."), what to do, and **Retry**. It clears by itself when the server is back. Data
  already on screen stays, marked as old. Portfolio joins in QW4.
- **4, the Screener:** numbers right-aligned under right-aligned headers.
- **6, Create alert:** its date goes through `DateField`.
- **8, no jumps:** Sectors › Map and Markets hold their place while they load; layout shift under 0.1, measured by an E2E
  test.
- **9, the Desk:** a step that waits for the plan says "Waits for the plan" in the muted colour; orange stays for a step
  that needs an action now.

**Answers (2026-12-24, before QW2):**
1. Portfolio's answer to a silent server moves here from QW4.
2. The four small findings outside the table are fixed too: Create alert's error far from its field, two identical
   Create alert buttons in the empty Alerts panel, a tooltip that stays over the panel its button just opened, and
   Portfolio's first row touching the tabs' line.

## QW3 — alerts on the chart
- **A line for each active price alert** of the charted symbol: thin and dashed, a bell and the level on the price axis.
  A spread's alerts show on the spread's chart. Alerts with no price level (a time, a % move, a watcher) have no line.
- **Dragging the line** moves the level by the symbol's tick; the level follows the pointer; **Esc** cancels. On release
  the alert is saved, and a toast with **Undo** puts it back. A locked chart does not drag.
- **A right-click on the chart:** **Create alert at 22.25** opens the form with the level filled. A right-click on the
  line: **Edit**, **Pause**, **Delete**.
- **The form's Level** starts at the last price; it opened empty in the review only because the prices had not loaded.
  It fills once they do, unless something was typed.
- **A switch** beside the chart's other marks (Settings › Chart): **Alert lines**, on.
- **In Bar Replay** the lines are hidden: an alert is about the live price.
- The line is a primitive in `frontend/src/chart/` through `ChartEngine`; the alerts' engine does not change.
- An alert on a drawing keeps following its drawing (LP5) and gets no second line.

**To ask before QW3:**
1. Does the right-click create at once, or open the form? (Recommended: the form, with everything filled.)
2. Alerts that already fired or are paused: hidden, or a faint line? (Recommended: a paused one faint, a fired one
   hidden.)
3. Does the snapshot picture hold the lines? (Recommended: no.)

**Answers (2026-12-24):** 1, the form. 2, only active alerts have a line: a paused one has none. 3, no. Also: the app had
no way to edit an alert, so **Edit** is the form, opened from the line only (the Alerts tab stays as it is); the stop and
target of **Alert my plan** have a line that can be paused or deleted, not dragged or edited; with one symbol on several
charts the line shows on each, and is dragged on the active one. The plan's "the alerts' engine does not change" did not
hold: changing an alert in place needed a route, and the review found that a moved alert had to forget the cooldown of an
earlier firing (ADR 0251).

## QW4 — the portfolio's face
- **3, the headline** on top of every tab: value, day's change, total gain, each in ₪ and in percent, through the
  existing `KpiStrip`; under it the date of the prices. Ledger health becomes one line that opens.
- **The day's change** is new arithmetic: Today has it for each holding only (units × the day's move, in the holding's
  currency, `HoldingMove.value_change`), with no total, no trades of the day and no dollar. One function in
  `backend/app/ledger`, with hand-computed tests, serves the headline, the map (A4) and Today's line (A7).
- **3, Holdings:** a total row; gains and losses in QW1's colours; a holding's weight.
- **A8:** a click on a header sorts; a Columns menu as in the watchlist; both are remembered.
- **2:** the page's loading, error and empty states are three different things; an unanswered server never looks like an
  empty portfolio.
- **4, 5, 6:** numbers right-aligned; the shared select with its arrow at the control height; dates through Settings ›
  Dates & time, `DateField` in the transaction and prices dialogs, also in the texts the backend writes
  (`app/ledger/performance.py`, `app/api/ledger_employer.py`).
- **7:** `#/portfolio/<tab>`, as in Sectors, so Back, a link and a window of its own work per tab.
- **8:** layout shift under 0.1 on every tab.
- **10:** the axis hint beside the portfolio's charts speaks of the portfolio.

**To ask before QW4:**
1. The day's change: against yesterday's close, with the day's own trades counted from their price, and the dollar's
   move inside it? (Recommended, with the dollar's part in the tooltip.)
2. Which columns show at first? (Recommended: Symbol, Shares, Price, Day, Value, Weight, Gain, Gain %.)

**Answers (2026-12-24, before QW4):**
1. The last session, the dollar inside it with its part in the tooltip; on a weekend the last session with its date.
2. The recommended eight, and Account when there is more than one. Costs, lots and the tax if sold are in the menu.
3. The total gain is two numbers side by side: since the start, and on what is held today.
4. A weight is of the whole portfolio, cash and funds in it.
5. The headline follows the account chosen and names it. On the tabs that are always of the whole portfolio the account's
   list is hidden and the headline is of every account.

Done as asked. `docs/adr/0253` has what the day's change is, and what it leaves out.

## QW5 — the portfolio seen, and private
- **A2, Hide amounts:** a button in the top bar and a key; every amount of yours shows as `••••`: Portfolio, Today,
  Agents, the Planner, the window's title, toasts, chart axes and tooltips. Percents, weights and market prices stay.
  The state is kept until it is turned off, and a mark in the top bar says it is on. An export keeps the full numbers
  and says so.
- **How it cannot leak:** hiding is done inside `format()`, by a kind of its own for an amount of the user's. Two places
  do not pass through it and are handled one by one: axes drawn on a canvas (`EquityChart`) and sentences the backend
  writes with an amount in them. A test opens every page with a known ledger, hides, and fails if one of its amounts is
  still in the page's text or titles; the canvas axes get a test of their labels' formatter.
- **A4, the map:** a view of Holdings with `components/treemap.ts`; a click opens the holding, the arrows move between
  squares, and a table with the same numbers stands behind it.
- **A5, Allocation:** each row a bar of its weight and a mark at the target; the distance stays written.
- **A7, Today:** the portfolio's card opens with one line: the day's change in ₪ and percent, and the holding that moved
  it most.

**To ask before QW5:**
1. Are share quantities hidden too? (Recommended: yes; quantity and price give the amount.)
2. The key? (Recommended: `Alt+Shift+P`; a letter alone, with Shift too, opens the symbol search, and `Alt+Shift+H`
   hides the drawings.)
3. Does the map colour by the day, or by the total gain? (Recommended: the day, with a switch.)

**Answers (2026-12-24, before QW5):**
1. Every amount in the app is hidden, by one rule with no exceptions; market prices, percents and weights stay.
2. Quantities are hidden too: units, lots, the quantities of transactions and of a sale.
3. A field that holds an amount shows dots until it is edited.
4. The key is `Alt+Shift+M`, and a button in the top bar.
5. The map is coloured by the day, with a switch to the gain, and holds everything: holdings, cash and funds.
6. Today's line shows every day there are holdings, with the session's date.

## QW6 — quick look and keys
- **A3, the card:** after a 400 ms hover on a symbol in the watchlist, Markets, the Screener, Holdings and Today, or by a
  key on the focused row: name, price, change, a small chart of three months, the next event, and your note if there is
  one. It never covers its own row, closes on **Esc**, and asks the server once per symbol.
- **A6, the strip:** SPX, BTC and ₪/$ with the day's change in the pages' top bar, where the chart's tools are not. It
  leaves the bar when there is no room; a click opens the chart; a switch turns it off.
- **A9, the interval:** a comma opens a small field; `15`, `4h`, `D` or `W`, then **Enter**. An interval that does not
  exist is said beside the field. The digits keep opening the symbol search.

**To ask before QW6:** which symbols the strip holds: these three, or your choice? (Recommended: your choice of up to
four, these three at first.)

**Answers (2026-12-24, before QW6):**
1. The strip holds up to four symbols of your choice, SPX, BTC and USDILS at first, and can be turned off.
2. The card works in every list of symbols: the plan's five, and Sectors, the Watch board and Agents too.
3. It opens after a rest of 400 ms anywhere on the row, or by the key; a switch turns the opening by the mouse off.
4. The key is `Alt+Q`, which also closes it.

## QW7 — the close
The guide's chapters against the screens and their pictures; the look matrix before QW1 and after QW6, with My colors
added to it; the walkthrough `frontend/e2e/demo-qw.spec.ts` whole; a `code-review` of the phase; one combined demo.

**Answers (2026-12-24, before QW7):**
1. No eye step of the phase was done yet: it closes as done, waiting for the demo.
2. The eye steps stay as they are, 15 of them, by round.
3. The before and after are small sheets in git.
4. Also in the round: the Portfolio's tables that are wider than the page. Not in it: a review of the screens the third
   review did not reach.

## In every round
- The questions of the round are asked in Hebrew before it starts.
- Numbers through `format(value, kind)`, colours from `tokens.css` only, one name for a symbol (`symbolName`), a new
  setting in `settingsIndex.ts`, a control in the guide and `controls.json`.
- Every new thing works by the keyboard and in all eight themes; a new motion respects Reduced motion.
- The end of a round as in `CLAUDE.md` §9: the cleanup pipeline, the area's tests, CI green, demo steps in the
  walkthrough and at most five for the eye.

## Left out
- **F4 and F5 of the second review** ([FL_PLAN.md](FL_PLAN.md)): the price warnings on every Portfolio tab (seen again in
  this review) and the repeated "Not tested" rows wait for the user's real data. QW4 only folds Ledger health.
- **Empty space at 1920 px** in Sectors and Today: the E2E data has few symbols; to be looked at on real data first.
- **Not reviewed:** a backtest's results, Agents with a model, the Planner after a run, dialogs other than Create alert.
- **What's new after an update** (idea 7 of Phase G) and sparklines in Holdings: offered before and left out then.
