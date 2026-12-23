# Phase ER review: before and after (ER7)

> Created by ER7 (2026-12-23), the close of Phase ER (the plan: "Phase ER" in [DESIGN_PLAN.md](DESIGN_PLAN.md)).
> Rounds ER0 to ER6 (ADRs 0220, 0223, 0226, 0229, 0231, 0235, 0239) were read against the review that opened the
> phase: its findings ER-F1 to ER-F8, its ideas A1 to A7 and its questions Q1 to Q6. The look matrix was shot
> before ER0 and after ER6. The phase changed how the app looks, not what it computes: no indicator, golden model or
> backend number moved, so `scripts/demo_day.py` has no check for it.
>
> **Severity:** as in the opening review: medium = wrong or hard to read in common use; low = a small gap or a
> misleading text; info = measured, nothing to fix.

## How it was read

- **The look matrix, before and after**, on the E2E data at 1440 × 900, with the animated backgrounds as their
  still frame:
  - **Before** is the code before ER0 (`841ef21`), shot with ER0's own spec from a worktree of that commit (the
    spec came with ER0): 6 themes × 8 chart backgrounds, and the 10 views in Dark and Light (68 pictures).
  - **After** is ER7's code: 8 themes × 13 backgrounds (104), the 10 views in Dark and Light plus Terminal mode on
    the chart and on Markets (22), and the page backgrounds behind Today and Markets in Dark and Light (28).
  - Only the 6 × 8 cells and the 20 views compare like for like; the rest is new.
  - The sheets below are small copies. `scripts/look-matrix` shoots the full pictures again.
- **The guide against the screens**:
  - every section ER edited, its labels checked against the components: Settings › Appearance, and in the chart
    chapter the page chip, Today, the camera menu, the replay's watermark and a chart's own background;
  - the counts that had aged: README's "six themes", and the look matrix's description in `CLAUDE.md` and in its
    scripts.
- **The guide's pictures**, retaken twice. A picture was kept only where it differed from the committed one by more
  than the two takes differed from each other, and the difference was the interface, not the date. Of 114, 38 were
  kept:
  - the phase's own changes: the selected segment without its frame (ADR 0220's promise), the checkbox in the
    theme's accent (ER3), the page chip on Calendar and Screener (ER4);
  - what other rounds had changed and not retaken: the Schematic tab in the rail's menu, two new buttons on a
    watcher's row, the label over the expression, the dialog's counts of indicators, the schema's number in About, and the Equity tab's worlds after the
    surtax's fix (`0e4ab88`: the Hold path's median moved, the share of worlds 66.00% to 65.50%).
  - The other differences were the fixtures' calendar against today's date ("Half day tomorrow", a price's age, a
    plan's end) and the clock, so those pictures stayed as they were. On the desk's two pictures the panel is also
    scrolled elsewhere: the desk's code has not changed since they were taken, and its News step reads the fixtures'
    earnings date against today's (unknown once it has passed).
- **The nightly runs since ER6**, whose Windows E2E job runs every spec.

## The review's findings

| # | What was seen (2026-12-22) | Round | Now | Checked by |
|---|---|---|---|---|
| ER-F1 | The Ticker tape over the volume and under the price scale's labels; a tape on every chart of a grid | ER1 | **fixed:** its own band under the volume, cut before the price scale, on the active chart only | `e2e/backdrops.spec.ts` at 960 and 1440 px: one chart and four, a replay, a wider price scale, the tape running and (Reduced) still |
| ER-F2 | Gradient and Candles barely visible on the dark themes; Ghost read as an area series | ER1 | **fixed:** both at the 12 % cap, the candles larger; Ghost softer, and said to be decorative | the close-ups below; the walkthrough's ER1 test (Settings' hint) |
| ER-F3 | The background chosen from a `<select>` of eight words | ER2 | **fixed:** a gallery of tiles in groups, each a small picture; a click puts it on the chart | `e2e/backdrop-gallery.spec.ts`, `BackdropGallery.test.tsx` |
| ER-F4 | On the rail's pages nothing in the top bar was current | ER4 | **fixed:** a chip after the views names the open page, with a menu of the five | `PageChip.test.tsx`, the walkthrough's ER4 test |
| ER-F5 | Amber terminal and Paper kept the blue accent | ER3 | **fixed:** the accent is Theme's own by default, and a saved blue reads as it | `e2e/themes.spec.ts`, the v4 migration's test in `tests/api/test_settings.py`, `tokens.test.ts` |
| ER-F6 | Today's eight equal cards; the empty states at the top of an empty page; Sectors half empty | ER4 | **fixed on the E2E data:** Today shows what is new first and folds the rest into one line; Watch board and Portfolio centre their first step over a sketch of rows. **Sectors on real data: open** (step 1831) | `TodayPage.test.tsx`, the walkthrough's ER4 test |
| ER-F7 | `.ux-profile.md` behind `tokens.css` | ER0 | **fixed** | read against `tokens.css` and ADRs 0112 and 0123 |
| ER-F8 | Two looks for a selected control | ER0 | **fixed:** filled with the accent, no frame, everywhere | the walkthrough's ER0 test |

## The ideas and the questions

| # | Idea | Round | Now |
|---|---|---|---|
| A1 | Procedural backgrounds | ER2 | Dots, Blueprint, Grain and Hatch |
| A2 | Regime as a background | ER2 | the Market Regime indicator's tint at its defaults, with no legend line; skipped while the indicator is shown (Q6) |
| A3 | The replay's watermark | ER5 | REPLAY and the date shown, on every chart |
| A4 | Follow Windows | ER3 | a day preset and a night preset of the user's choice |
| A5 | Two more presets | ER3 | High contrast (text at 7:1) and True black |
| A6 | A background per chart | ER5 | right-click › **Background of this chart…**, kept in the layout |
| A7 | A snapshot with its background | ER5 | the camera menu's **With the background**, remembered |

The answers to the questions:

- Q1 and Q3 were yes, and made ER6: the still backgrounds behind Today's and Markets' cards, half as strong, and
  Terminal mode on Amber terminal.
- Q2 kept the 12 % cap, with larger candles instead.
- Q4 chose the chip over adding the five pages to the view switch.
- Q5 made Theme's own the default accent.

## Found in ER7

| # | Severity | What | Status |
|---|---|---|---|
| ER7-1 | low | In a menu, an unticked toggle drew nothing beside it, so it read as an action. Examples: the camera's **With the background**, **Logarithmic scale**. Found in ER5 | **fixed** (the user's choice of three): a menu with a toggle or a choice keeps a column for the tick on every row, as desktop menus do. Checked by `ActionMenu.test.tsx` and the walkthrough's ER7 test |
| ER7-2 | low | Follow Windows failed the nightly Windows E2E, 0.302 against 0.3: its measure took in the time axis' labels, which are wider on Windows | **fixed:** the test reads the axis' border line (about 0.86 on Paper, 0.16 on Midnight) |
| ER7-3 | low | Counts that had aged: README's "six themes"; the look matrix described without the pages and Terminal mode | **fixed** |
| ER7-4 | info | The eye steps of ER0 to ER2 asked for a look matrix of 48 and 20 pictures; it now shoots 104, 22 and 28 | **closed** (the user's choice): those three steps are now one. Steps 1782 and 1821 are closed by tests and archived |
| ER7-5 | low | The page chip from the keyboard: after a page was picked in its menu, the focus was lost to the page's body, because the next page's chip is a new element. Found by the test written to close half of step 1832 | **fixed:** the next page's chip takes the focus over. `PageChip.test.tsx` fails without the fix |
| ER7-6 | low | A right-click by the window's edge cut a menu's rows off: the chart's and the watchlist's context menus kept inside the window by a guess of their width, which ER7-1's column outgrew by 22 px (a larger Text size already did). Found by the code review | **fixed:** a menu opened at the pointer measures itself and moves back inside the window; the guesses are gone. Checked by `ActionMenu.test.tsx` and `smoke.spec.ts` |

## Before and after

### The chart: 6 themes × 8 backgrounds

Before ER0 (rows: Dark, Light, Midnight, Graphite, Amber terminal, Paper):

![The look matrix before ER0: six themes, eight backgrounds](img/er-review/chart-before.jpg)

After ER6, the same cells:

![The look matrix after ER6: the same six themes and eight backgrounds](img/er-review/chart-after.jpg)

### Close-ups

![Six cells before and after: the Ticker tape, the drifting candles, Gradient, Ghost, Amber terminal and Paper](img/er-review/closeups.jpg)

- **Ticker:** the tape in its band under the volume, left of the price scale (ER-F1).
- **Candles and Gradient:** visible on Dark at the 12 % cap; the drifting candles are larger, not stronger (ER-F2).
- **Ghost:** softer behind the bars (ER-F2).
- **Amber terminal and Paper:** each in its own accent, amber and terracotta: the current view and the selected
  watchlist row (ER-F5).

### The ten views, Dark and Light

Before ER0:

![The ten views in Dark and Light before ER0](img/er-review/views-before.jpg)

After ER6: Watch board and Portfolio with their first step in the middle, and Today folded (ER-F6):

![The ten views in Dark and Light after ER6](img/er-review/views-after.jpg)

### New in Phase ER

The four patterns and Regime (ER2), on Dark, Light, Paper and Amber terminal:

![Dots, Blueprint, Grain, Hatch and Regime on four themes](img/er-review/new-backgrounds.jpg)

High contrast and True black (ER3):

![High contrast and True black with five backgrounds](img/er-review/new-themes.jpg)

Terminal mode on Amber terminal, the chart and Markets (ER6):

![Terminal mode on the chart and on Markets](img/er-review/terminal.jpg)

The page backgrounds behind Markets' and Today's cards, Dark and Light (ER6):

![The seven page backgrounds behind Markets and Today, Dark and Light](img/er-review/pages.jpg)

## What is left

- **The demo of the phase**, waiting for the user: the walkthrough's videos (`scripts/demo-videos ER`, ER7's steps
  1903 and 1904 among them) and the eye steps in `HANDOFF.md`, ER7's 1905 to 1907 last. None of them was done
  before ER7.
- **Real data:** step 1831, Sectors and Markets at 1440 × 900 on the user's own data. It is the one check the review
  could not make on the fixtures; what it finds becomes a round of its own.
- **Only on the user's machine:**
  - Follow Windows with Windows itself;
  - the gallery's focus frame on the user's screen (the arrows and the chip's keys are now tests);
  - True black on an OLED screen;
  - Terminal mode at 1m and in a grid;
  - a snapshot pasted into another app.
- **Not judged by a test:** whether the animated backgrounds move calmly enough. Only their still frames are in the
  matrix.
- **Known limits, kept and written in the guide:**
  - Ghost is decorative, not on the time axis;
  - Regime shows at its defaults;
  - only the still backgrounds go behind the pages;
  - Terminal mode exists on Amber terminal only.
