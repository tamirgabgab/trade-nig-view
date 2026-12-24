# Phase QW review: before and after (QW7)

> Created by QW7 (2026-12-24), the close of Phase QW (the plan: [QW_PLAN.md](QW_PLAN.md)). Rounds QW1 to QW6 (ADRs
> 0248, 0249, 0251, 0253, 0254, 0257) were read against the review that opened the phase: its findings 1 to 10 and its
> additions A0 to A9. The look matrix was shot before QW1 and after QW6. No calculated number moved in the phase.
>
> **Severity:** medium = wrong or misleading in common use; low = a small gap; info = seen, nothing to fix.

## How it was read

- **The look matrix, before and after**, on the E2E data at 1440 × 900:
  - **Before** is the code just before QW1 (`224679c7`), **after** is QW6's with the wide tables of QW7 (`b2437856`). Both were
    shot with one spec: 8 themes × 13 chart backgrounds, the 10 views in Dark and Light, and the page backgrounds.
  - Two sets are new in the spec: four tabs of the Portfolio with a sample ledger, in Dark and Light, and **My
    colors** (blue and orange) in the eight themes on Portfolio and Markets. The first was shot before too; the second did not
    exist then.
  - The pictures were compared pixel by pixel. On Markets, Sectors, Planner, Agents, Research, Calendar, the Watch board
    and the page backgrounds behind Markets, only the top bar moved: the market strip and the Hide amounts button.
- **The guide against the screens:** the 147 lines the phase added, each name in bold looked up in the code. None names
  a control that is not there.
- **The guide's pictures**, all taken again (44 shots). Three are kept: the quick look (new), the plan's alerts, now
  drawn on the chart, and a wide window's top bar. In the rest the difference was the date, the clock or a shift of one
  pixel, and on the chart's pictures at 1280 px the word "Saved" beside the layout's name, which QW2 took away: not
  worth 14 MB in git.
- **The code of the phase**, all six rounds together, by `code-review` at high: what each round's own review cannot see
  is where two rounds meet. Its findings are QW7-2 to QW7-8 below.

## The review's findings

| # | What was seen (2026-12-24) | Round | Now | Checked by |
|---|---|---|---|---|
| 1 | The snapshot button cut by the window's edge at some widths | QW2 | **fixed** | `quick-wins.spec.ts`, 1280 to 1920 px |
| 2 | A silent server: "Failed to fetch", and empty tables in Portfolio | QW2, QW4 | **fixed:** one note over every page, and it fills in by itself | `quick-wins.spec.ts`, `ServerDown.test.tsx`, `PortfolioPage.test.tsx` |
| 3 | The Portfolio had no headline and no total row, and its gains no colour | QW1, QW4 | **fixed** | the walkthrough's QW4 test |
| 4 | Numbers aligned left in Portfolio and in the Screener | QW2, QW4 | **fixed** | the walkthrough (the Screener); the sheet below (Portfolio) |
| 5 | Selects 40 px high, without an arrow | QW4 | **fixed** | the sheet below |
| 6 | Dates that ignored Settings › Dates & time | QW2, QW4 | **fixed** | the walkthrough |
| 7 | The Portfolio's tabs had no address | QW4 | **fixed** | the walkthrough's QW4 test |
| 8 | Pages that jumped while they loaded | QW2, QW4 | **fixed:** a layout shift under 0.1 | `quick-wins.spec.ts`, every tab of the Portfolio included |
| 9 | Eleven orange "Missing" badges on the Desk | QW2 | **fixed:** a step that waits for the plan says so | `deskSteps.test.ts` |
| 10 | "the strategy fills ¼…" beside the portfolio's charts | QW4 | **fixed** | `EquityChart.test.tsx` |

| # | Addition | Round | Now |
|---|---|---|---|
| A0 | Gain and loss colours of your own | QW1 | **My colors**, moved only as far as each theme needs to be read; the candles keep theirs |
| A1 | Alerts on the chart | QW3 | a line for each price alert, dragged with Undo; Create alert on a right-click |
| A2 | Hide amounts | QW5 | one button and `Alt+Shift+M`, on until turned off |
| A3 | A quick look at a symbol | QW6 | in every list, by a rest of the mouse or `Alt+Q` |
| A4 | The portfolio's map | QW5 | by weight, coloured by the day or by the gain |
| A5 | Allocation as bars | QW5 | with a mark at the target |
| A6 | A market strip | QW6 | up to four symbols of your choice |
| A7 | The day's total in Today | QW5 | the first line of its Portfolio card |
| A8 | Holdings sorted, its columns chosen | QW4 | kept with the settings |
| A9 | The interval from the keyboard | QW6 | a comma, then `15` or `4h` |

## Found in QW7

| # | Severity | What | Status |
|---|---|---|---|
| QW7-1 | medium | In a narrow window three tables of the Portfolio pushed the whole page sideways, its tabs with it: Tax years (from 1280 px, by 102), Past episodes and Gains and losses sold (from 1024) | **fixed** (the user's choice): each scrolls in its own frame. `portfolio.spec.ts` at 960 px |
| QW7-2 | medium | With Settings › Numbers on fewer digits, an alert dragged or made on the chart was saved at the digits shown, not at the symbol's tick (QW3 beside DEF1) | **fixed**, the form's own rounding too. `ChartEngine.test.ts`, `ChartContextMenu.test.tsx`, `AlertDialog.test.tsx` |
| QW7-3 | medium | Hidden amounts stayed readable in a symbol's note: on the chart, the symbol's card and the watchlist (QW5 beside SA1) | **fixed.** `hide-amounts.spec.ts` |
| QW7-4 | medium | An import of settings with no privacy section showed the amounts again | **fixed.** `settingsSync.test.ts` |
| QW7-5 | medium | Hide amounts turned on while the server was silent was lost at the next reload | **fixed**, also while another setting's save is on its way. `settingsSync.test.ts` |
| QW7-6 | medium | Undo after a reset of the settings could show amounts hidden since | **fixed.** `SettingsDialog.test.tsx` |
| QW7-7 | medium | The chart's average cost line said the user's price on the axis | **fixed:** no cost line while the amounts are hidden. `useChartMarks.test.tsx` |
| QW7-8 | medium | Sentences written raw: a thesis's sell condition, a day note's tooltip, a void's reason, Claude's lists | **fixed.** `hide-amounts.spec.ts` (the thesis); the others use the same function |
| QW7-9 | low | A chart opened again loses the free space at its right (Settings › Chart's right margin): the layout keeps the first and last bars seen, not the space after them. It was so before the phase too | **fixed** (the user's request, 2026-12-24): the layout keeps the empty bars after the newest one, and such a chart opens on its newest bar again with that room, whatever came since. `visibleRange.test.ts`, `workspace.spec.ts`, `multichart.spec.ts` |

## Before and after

### The pages

![Chart, Today and Screener, before QW1 and after QW6, in Dark and Light](img/qw-review/pages.jpg)

- **The top bar** of every page: the market strip and Hide amounts. On the chart, the layout's name no longer says
  "Saved", and the snapshot button is whole.
- **Today:** the movers are coloured. **Screener:** the four ready screens (they are Phase UI's, UI2).

### The Portfolio, with a sample ledger

![Four tabs of the Portfolio, before QW1 and after QW6, in Dark and Light](img/qw-review/portfolio.jpg)

- The four numbers over the tabs, gains and losses in colour, numbers aligned right, the total row, the selects, the
  bars of Allocation, Ledger health in one line. The rows of sections under the tabs are Phase UI's (UI2).

### My colors, in the eight themes

![Blue gains and orange losses on Portfolio and Markets, in the eight themes](img/qw-review/my-colors.jpg)

## What is left

- **The demo of the phase:** the user approved the phase on 2026-12-24; its steps are in `docs/history/demo-archive.md`.
- **Not reviewed** (the plan's Left out, and the user's choice in QW7): a backtest's results, the Planner after a run,
  and the dialogs, as screens. Hide amounts was tested on them.
- **Known limits, written in the guide:**
  - an amount in a free text with no currency or unit beside it cannot be told, and stays;
  - a day note's own field shows its text while it is open;
  - the quick look has no way to open by touch;
  - the market strip's USDILS is the market's rate, not the Bank of Israel's.
