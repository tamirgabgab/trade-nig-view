"""README, ARCHITECTURE, the UX profile and the ADRs' statuses for round FL1; every old text is found exactly once."""
R = '/home/user/trade-nig-view/'
def sub(name, pairs):
    p = R + name; s = open(p, encoding='utf-8').read()
    for a, b in pairs:
        assert s.count(a) == 1, (name, s.count(a), a[:100])
        s = s.replace(a, b)
    open(p, 'w', encoding='utf-8').write(s)

# The ADRs' own names in ADR 0245's links.
sub('docs/adr/0245-one-name-one-menu-the-keys-and-a-window.md', [
    ('(0186-recent-notes-ics-seasonality-profile.md)', '(0186-small-additions.md)'),
    ('(0103-ui-primitives-one-profile.md)', '(0103-shared-primitives.md)'),
])

sub('README.md', [
("""  notes stay in view and the model's fixed assumptions fold under "Assumptions (N)", open on a tab's first time.
""", """  notes stay in view and the model's fixed assumptions fold under "Assumptions (N)", open on a tab's first time.
- **Flow** (FL1, ADR 0245): one short name for a symbol on every screen (SPX, not `^GSPC`); a right-click on any
  symbol, in every list, opens it on the chart or beside it, makes an alert or a note on it, or adds it to the
  watchlist; `Space` and `Shift+Space` go through the watchlist from the chart; the window's title shows the
  symbol's price and the unread count; `Ctrl+K` opens on the last five commands and puts any page in a window of its
  own for a second screen; the movers and the Screener show a line of the last 20 closes; a term with a dotted
  underline (PBO, QLIKE, VaR) shows its definition on hover.
"""),
("""- One Settings dialog on the gear: its sections in a list (General, Appearance, Chart, Numbers, Dates & time, Currency, Day trading, Market data,
  Calculations, Backtests, Planner, Equity, Agents, Claude, Indicators & drawings, My defaults, Storage, Keys & privacy,
  About), a search
  over every setting, Reset section and Reset all with Undo, and Export/Import of a JSON file. The settings live in
""", """- One Settings dialog on the gear: its 23 sections in a list under five headings (Display, Data & analysis, Money,
  Automation, Defaults & app), a dot beside a section that differs from the app's defaults, a search over every
  setting, **Changed only** (every setting you changed, each with its own Reset; FL1, ADR 0245), Reset section and
  Reset all with Undo, and Export/Import of a JSON file. The settings live in
"""),
("""- **One process** (OP1, ADR 0207): the desktop icon starts one backend that serves the built page on
  http://localhost:5173 beside the API on 8000, building the page again first when an update changed it (a failed
""", """- **One process, one window** (OP1, ADR 0207; FL1, ADR 0245): the desktop icon opens ChartLab in a window of its own
  (Edge, Chrome or Brave; a tab in another browser) and starts one backend that serves the built page on
  http://localhost:5173 beside the API on 8000, building the page again first when an update changed it (a failed
"""),
("""page first when the update changed it) and opens the browser; offline, it starts the version on disk. Other scripts:""",
 """page first when the update changed it) and opens it in a window of its own (Edge, Chrome or Brave; another browser opens
a tab); offline, it starts the version on disk. Other scripts:"""),
])

sub('docs/ARCHITECTURE.md', [
("""each market's breadth and the US stocks' news of the day, read from the cache with `/sectors`' functions;""",
 """each stock's last 20 closes (`spark`), each market's breadth and the US stocks' news of the day, read from the cache with `/sectors`' functions;"""),
("""version). The frontend keeps the open layout's name in localStorage, loads it on start and autosaves it a second after
any change (and on `pagehide` with `keepalive`); on a 409 the window's chart wins on top of the newer revision.""",
 """version). The frontend keeps the open layout's name in localStorage, loads it on start and autosaves it a second after
any change (and on `pagehide` with `keepalive`); on a 409 the window's chart wins on top of the newer revision. A window
that has not shown its chart yet (a page on a second screen) saves nothing (ADR 0245)."""),
])
sub('docs/adr/0119-settings-document.md', [("- Status: Accepted (2026-12-06).\n", "- Status: Accepted (2026-12-06); amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (the settings' index).\n")])
sub('docs/adr/0158-pair-symbols-indexed-baseline.md', [("- Status: Accepted (2026-12-12)\n", "- Status: Accepted (2026-12-12); amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (a pair's name)\n")])
sub('docs/adr/0186-small-additions.md', [("- Status: Accepted (2026-12-18)\n", "- Status: Accepted (2026-12-18); amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (what enters Recent)\n")])
sub('docs/adr/0207-one-process-and-a-smaller-bundle.md', [("- Status: Accepted (2026-12-20)\n", "- Status: Accepted (2026-12-20); amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (the icon opens a window of its own)\n")])
