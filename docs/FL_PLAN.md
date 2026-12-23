# Phase FL — Flow: one name, one menu, the keys (plan)

- Status: **built 2026-12-23** ([ADR 0245](adr/0245-one-name-one-menu-the-keys-and-a-window.md)), one round (FL1), the user's choice; approved by the user on 2026-12-24.
- Asked for by the user on 2026-12-23: a second UX/UI review, after Phase ER, listed seven findings and nine additions.
  The user asked for all of them in one round, without the two findings that need his real data (F4, F5 below).
- No number moves: no indicator, backtest, journal, Planner or paper-account value changes. No `app.db` migration and
  no new dependency. LK16 and RM11 start after this round, and check their guides and pictures on the new screens.

## What the round does

| # | Finding or addition | What is built |
|---|---|---|
| F1 | One symbol has two names (`^GSPC` here, SPX there) | The short name on every screen, in Telegram's title and in the browser's notifications; a pair takes its legs' short names |
| F2 | A rule row breaks over five lines and its remove button lands anywhere | Selects as wide as their choice, the button always at the row's end, a line between rows; "until" reads **stays true until…** |
| F3 | The Screener's header holds seven controls, two of them red and disabled | **Rename** and **Delete** in a menu beside **Save screen**; a disabled red button is grey everywhere |
| F6 | 23 Settings sections in one list, and no sign of what was changed | Headings over the same order; a dot beside a section that differs from the app's defaults; **Changed only** lists each such setting with its own **Reset**; the search finds every setting |
| F7 | 13 tabs in Sectors, in one strip | Two named groups, **Quant** and **Studies**; no tab moves |
| 1 | The browser's tab always says ChartLab | A live title: the symbol, its price and the day's change on the chart, the page's name elsewhere, the unread count in front |
| 2 | The desktop icon opens a browser tab | A window of its own, in the browser that opens the user's links |
| 3 | Going through a watchlist takes a click a symbol | The arrows in the list, and Space / Shift+Space (Alt+↓ / Alt+↑) from the chart |
| 4 | A right click on a symbol works in two lists only | One symbol menu in every list of symbols |
| 5 | The movers and the Screener show a number with no shape | A line of the last 20 closes there; the company's name in Today's movers |
| 6 | Explanations fill the pages | The 15 longest paragraphs cut to about two lines; the rest is in the guide and the learn pages |
| 7 | PBO, QLIKE, DSR and others are explained only in the glossary | Their definition on hover or keyboard focus, on 14 screens |
| 8 | Ctrl+K forgets what was just used | **Recent**: the last five commands, before anything is typed |
| 9 | A second screen needs a second tab and a lot of clicks | **Open … in a new window** in Ctrl+K, one command a page |

Three faults found on the way are fixed with it: notifications "while ChartLab is hidden" hardly worked, since the
page stopped asking once it was hidden; a saved pair showed as `/SPY` in the watchlist, and `SPX/QQQ` became
`^GSPC/QQQ` when saved; two open windows overwrote each other's layout.

## Answers (2026-12-23, before FL1)

| # | Question | Answer |
|---|---|---|
| 1 | The order against LK16 and RM11, which have not started | This round first |
| 2 | How the desktop icon opens ChartLab | A window of its own, in the browser that opens his links (Edge, Chrome or Brave; any other keeps a tab) |
| 3 | What goes on a second screen | A page in a window of its own, from Ctrl+K. Not a chart that follows the main window, and not a second chart with its own layout |
| 4 | Space when the watchlist is not on screen | Does nothing: only while the list is on screen |
| 5 | A setting that hides explanations | No setting: the 15 longest paragraphs are shortened. Every warning and every number of the run stays |
| 6 | A mark on a setting that differs from the default | A dot beside the section, and **Changed only**: one list with a **Reset** each. Not a mark beside every field |

## Defaults not asked (the user may change them)

- **Where a symbol keeps the data's ticker**: what the user typed (the Portfolio's ledger and the Planner), input
  fields, addresses, stored values and CSV files. The errors that name what a provider was asked for keep it too.
- The symbol menu sits on the button that stands for the symbol, not on the whole row, so a number beside it can still
  be selected and copied. Items: **Open on the chart**, **Open beside the chart** (or **Open in chart 2**), **Create
  alert…**, **Add note…**, **Add to** the open watchlist, **Copy** the name.
- **Add to** a watchlist from the Portfolio's Holdings copies the symbol alone. Claude's tools read the watchlists
  and not the ledger, so nothing there says that the symbol is held.
- **Create alert…** from a list opens over the page and offers what needs no chart: price, time of day, the opening
  bell, a move in percent, the opening range and a broken correlation.
- The keys: the row moves at once and the chart follows 150 ms after the last press; they stop at the ends of the
  list, are off in a replay, and one Ctrl+Z goes back to where the run began. Symbols only passed on the way do not
  enter **Recent** (this changes ADR 0186's rule).
- The title never shows an amount or a holding. Its price is the day's quote, as on the watchlist.
- With two windows open one of them plays the sounds, and a window that has shown only pages does not save the layout.
- **Recent** in Ctrl+K is kept in the browser, like the last page: a habit, not a setting.
- The Settings headings: Display, Data & analysis, Money, Automation, Defaults & app. No section moves.

## Left out

- F4 (the ledger's warnings on every Portfolio tab) and F5 (the repeated "Not tested" and "Not enough yet" rows): they
  need the user's real data.
- A chart or a panel that follows the main window, and a second chart with its own saved layout: a phase of its own.
- Keys inside the Screener, the movers and the Watch board: they are pages over the chart, so nothing could follow.
- Sparklines in Holdings, the Watch board and Sectors; glossary marks in sortable headers, forms, the Planner and the
  Portfolio; Portfolio's own paragraphs (RM11 closes that guide).
