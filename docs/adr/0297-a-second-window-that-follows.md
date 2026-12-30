# ADR 0297 — A second window that follows the first

- Status: Accepted (2026-12-30)
- Round: DH7 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0085 (several charts, the crosshair by time), 0112 (addresses), 0245 (a page in a window of its own) and 0292 (a chart that
  waits). No change of `app.db` or of the API, no new dependency.

## Context
A page could be opened on a second screen, not a chart. The windows did not speak to each other: a symbol clicked in the Portfolio on the second screen took that window's chart, and two chart
windows saved the same layout, the last one winning.

The user chose (2026-12-30): the main window alone leads; the symbol always follows, and the interval and the crosshair by two choices, both off at first; a symbol clicked in a page's window
goes to the main window's chart; one window follows.

## Decisions
- **A window's part is in its address** (`/?window=follow`, `/?window=page`; none: the main one), so it is known before the stores are made, and a reload keeps it.
- **The windows talk over a BroadcastChannel** (`store/windowLink.ts`): the symbol and the interval of the main chart, the time under its crosshair, a symbol clicked in a page's window, and
  a symbol whose drawings were saved. Nothing passes through the server, no amount and no holding.
- **The main window holds a Web Lock** while it is open. The others wait for it, so they learn that it closed without asking, however it did. Of several, the first opened leads.
- **The look of the window that follows is its own**: its chart, indicator, structure, workspace and side panel stores have keys of their own, starting from the main window's, and its layout is
  **Second window**, saved and backed up as any other.
- **Picking a symbol there stops it.** What changes the symbol by itself does not: a stored layout, another chart of the grid, a symbol that is in no list any more.
- **A symbol waits for a replay, a drawing or a dialog to end**, in the window that follows and in the main one: a form open on AAPL never becomes NVDA's.
- **Of symbols passed quickly only the last is loaded** (150 ms).
- **Drawings saved in one window are read in the others.** Both windows are on the same symbol now, and before this the second edit would have been refused and lost.
- **Undo puts back its own step's change** and keeps what the other window did meanwhile. In one window nothing is different.
- **One function charts a symbol clicked on a page** (`showOnChart`), in place of some twenty copies. What this window's chart alone has (an agent's trades, a drawing that Claude proposed) opens
  in this window.

## Not done
- Where the windows stand on the screens, and windows opened again by themselves.
- Following between browsers or computers, and groups of windows by colour.
- More than one window that follows.

## The review
Eleven findings, all mended; the tests are in `followMain.test.ts`, `showOnChart.test.ts` and `e2e/windows.spec.ts`:
- Undo in one window deleted what was drawn in the other since.
- A symbol just added, whose list came late, was put over the next one, and an interval that came with it was lost.
- Undo in the window that follows went back to an earlier symbol and stopped it, or stuck on a drawing of another symbol.
- A symbol clicked in a page's window took the main chart under an open dialog, a replay or a drawing.
- A symbol removed since the last time opened the window as not following.
- **Open** on a drawing proposed by Claude, in a page's window, sent the symbol away and never offered **Apply**.
- A main window opened again counted as a change of its interval.
- The crosshair's mark stayed on a bar's number when another symbol's bars came, and stayed for good when the main window closed.
- The news, the data quality and the watch board's symbols did not go to the main window with their tab or indicators.
