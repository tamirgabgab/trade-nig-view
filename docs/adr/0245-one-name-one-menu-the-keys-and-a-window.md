# ADR 0245 — One name for a symbol, one menu for it, keys that go through a list, and ChartLab as a window

- Status: Accepted (2026-12-23)
- Round: FL1 (`docs/FL_PLAN.md`; the user's answers are in its "Answers"). Amends ADR [0119](0119-settings-document.md)
  (the settings' index, one setting's reset), [0158](0158-pair-symbols-indexed-baseline.md) (a pair's name),
  [0186](0186-small-additions.md) (what enters Recent) and
  [0207](0207-one-process-and-a-smaller-bundle.md) (how the desktop icon opens the page). No number, indicator or
  golden model moves, no `app.db` migration, no new dependency.

## Context
A second review of the UI, after Phase ER, looked at how the app is used and not at how it looks. The same symbol was
`^GSPC` on one screen and SPX on another. A right-click on a symbol worked in two lists of about fifteen. Going through
a watchlist took a click a symbol. The browser's tab always said ChartLab, and the notifications "while ChartLab is
hidden" hardly came, since the page stopped asking the backend once it was hidden. The Settings dialog did not say what
had been changed, and its search could not find about 97 of its settings.

## Decision

**A symbol's name.** Wherever the app itself writes a symbol, it writes the universe's display name: `symbolName()` in
the frontend, from the list `/api/symbols` already sends, and the same list's in the backend's own messages (Telegram's
title, the follow-ups'). Two rules, until now implied and stated here:
- *The ticker stays the data's* in values, keys, addresses, requests, input fields, file names and a CSV's cells, so a
  link, a saved document or a file can be matched with another. A provider's error keeps the ticker it was asked for,
  and a note already stored keeps its words.
- *What the user typed stays as typed*: the Portfolio's ledger and the Planner. Neither is limited to the universe.

A pair is named by its legs' names (SPX/QQQ), in one place in the backend, whenever it is listed; the saved symbol
(`SYN:…`) and its definition do not change. Until the list has loaded, a name is the ticker.

**One menu for a symbol.** `SymbolMenu`, mounted once, listens for `contextmenu` and opens on the nearest element that
carries `data-symbol-menu`. That element is the button or tile that stands for the symbol, never the whole row, so a
number beside it can still be selected, and the browser's own menu stays everywhere else. The items come from one hook,
`useSymbolItems()`, which the watchlist's rows (with items of their own after it) use too. A symbol outside the
universe has no menu, since no item could work.
- **Create alert…** opens the alert's dialog on that symbol over the page that is open. It offers what needs no chart;
  an indicator's or a drawing's alert is offered only for the chart's own symbol.
- **Add to** a watchlist from the Portfolio's Holdings copies the symbol, with no quantity and no cost. A watchlist is
  not the ledger, and Claude's tools read watchlists without XY16's switch. The user was told, and the guide says so.

**Keys that go through the watchlist.** The table is a `grid` with one Tab stop. `↑` `↓` `Home` `End` move in it; from
the chart `Space` and `Shift+Space`, and `Alt+↓` and `Alt+↑`, which also work after a click on a toolbar's button. They
work only while the list is on screen and not in a replay. The highlight moves at once and the chart follows 150 ms
after the last press, so holding a key asks the server for one or two symbols and not for forty. A run of presses is
one undo step. A symbol reached by these keys does not enter Recent (ADR 0186 said "however it was picked"): ten
presses would empty that list of the symbols the user looked for.

**A window.**
- *Its title*: the active chart's symbol, last price and day's change, or the open page's name, with the bell's unread
  number in front. Never an amount or a holding: a title is seen on the taskbar, in Alt+Tab and in the browser's
  history. It asks for the one symbol's quote.
- *A window of its own*: `dev.ps1` reads which browser opens the user's links and, for Edge, Chrome and Brave, starts it
  with `--app=`. Anything else, and any failure on the way, opens the address as before. The origin stays
  http://localhost:5173, so nothing the browser keeps is lost. The window takes its name and icon
  from the page; there is no manifest and no service worker.
- *A page on a second screen*: the palette's **Open … in a new window**. Windows of one app share the settings and the
  data and nothing else. A window opened on a page holds an older copy of the chart: it saves only what was
  chosen in it, field by field on top of the stored layout, and takes the rest from there each time its chart is shown.
  So a symbol clicked in it does not undo the indicators another window added meanwhile, and an indicator applied from
  the chat over a page is kept. Windows whose chart is on screen are as before: the last to save wins.
- *A hidden window goes on asking* for alerts, the paper accounts' notes, the inbox, a leaderboard's and the backfill's
  progress (`refetchIntervalInBackground`). ADR 0105's rule about a hidden *page* of the app stands: that one stops.
- *One window rings*: of the windows open on one browser, the first to take a lock (`navigator.locks`) plays an event's
  sound. Without the API each plays, as before. A visible window holds a lock too, and a hidden one shows no browser
  notification while it is held: the user already sees the message in the visible one.

**Settings.** `settingsIndex.ts` is one list of every setting: its name on screen, its section and its path in the
document. The search, the dot beside a section that differs from the app's defaults, **Changed only**, one setting's
**Reset** and the Tax section's reset read it. A test fails on a setting that is neither in the list nor named as one
that is no setting (favourites, what was last seen or used). The sections stand under five headings in the order they had.

**Smaller parts.**
- `Tabs` takes `groups` (a first tab and its group's name), drawn outside the accessibility tree: one list, one Tab
  stop. Sectors has Quant and Studies.
- A rule row's fields wrap in a block of their own, with the button that removes the row always at its end, and **stays true
  until** instead of **until**. The rule, its text and its evaluation do not change.
- The Screener's **Rename** and **Delete** of a saved screen are in a menu beside **Save screen**.
- A disabled `danger` button has the neutral border and text (this completes ADR
  [0103](0103-shared-primitives.md)): red means "this will remove", which a disabled button will not.
- A label that is a glossary term (`Term`, by the exact text in `TERMS`) shows its definition on hover or focus, read
  from the glossary's page, so the words are written once. Not in a sortable header, a button or a form's label.
- `spark`, the last 20 closes, on Today's movers, Markets' stocks and a screen's hits. A result stored before it reads
  as an empty line.
- The palette's **Recent**: the last five commands picked there, in this browser. A habit, not a setting.

## Consequences
- A new screen writes `symbolName(symbol)`, puts `data-symbol-menu` on its symbol buttons, and a new setting gets its
  line in `settingsIndex.ts`; the tests fail on the last, and the first two are a reviewer's to see.
- The page asks the backend while it is minimised, a few light requests a minute.
- The own window was tried on Windows only by the user: CI's Windows job checks that the browser is found and that
  opening never fails, not that a window appears.
- The user guide, 45 of its pictures and the shortcuts' table changed with it.

## Alternatives considered
- **A menu on the whole row**: simpler to hit, but it takes the browser's Copy from every number in the table.
- **Space always, also with the list closed**: the user chose only while the list is on screen, so that what comes next
  is seen, and a stray Space does nothing.
- **A dot and a Reset beside each of about 250 fields**: 31 files for what one list gives; the user chose the list.
- **An "Explanations" setting**: the longest paragraphs were cut instead, by the user's choice. Every warning and every
  number of the run stayed.
- **An installed web app (a service worker, a badge on the icon)**: its icon would open the page without starting or
  updating ChartLab.
- **A chart that follows the main window, or a second chart with its own layout**: a phase of its own.
