# Phase PU — The user guide (plan)

- Status: **done** (2026-12-03): UG0 and UG1 (2026-12-02, [ADR 0087](adr/0087-user-guide.md)), UG2 and UG3
  (2026-12-02, one session), UG4 and UG5 (2026-12-02, one session), UG6 and UG7 (2026-12-03, one session); planned
  2026-12-02. From now on each round keeps its chapter and `controls.json` current (CLAUDE.md §9). Asked for by the user on 2026-12-02: one document that explains the whole app,
  what every button does, how to build a strategy, the paper agent, the indicators, how to use and start everything.
  Rounds UG0 to UG7; sizes and models in the tables under [Rounds](#rounds). One round per session unless the user decides
  otherwise.
- The user's answers (2026-12-02): [The user's answers](#the-users-answers-2026-12-02).

## Goal

ChartLab has grown to four views, about twenty sidebar tabs, a strategy lab, a planner and live data, and the only
explanations are the indicators' learn pages, tooltips and the ADRs, which are written for the code. The guide
explains the app to its user: where each thing is, what each control does, how to get from a question to an answer
(a chart, a backtest, a plan), and what each tool does **not** tell you.

In verification terms, the UI is the DUT, the guide its specification for the user, and a coverage test checks that
every control the UI exposes is described; a control added later without a line in the guide fails CI.

## The user's answers (2026-12-02)

| Question | Answer |
|---|---|
| Language | English, like the app and the repo (no exception in `CLAUDE.md`) |
| Where it lives | Inside the app: a Guide part of the existing Learn drawer, and a `?` on each panel that opens its section; the pages are Markdown in `docs/guide/`, readable on GitHub too |
| Order against Phase 5 (the paper agent) | In parallel: UG and AG rounds interleave, in the order the user picks each session; each AG round writes its own chapter |
| Depth | Every button, tab and field (with the coverage test); screenshots taken automatically; the concepts and limits of each tool (what it does not say: survivorship, Deflated Sharpe, provisional bars...) |

## Design

- **Pages:** `docs/guide/<chapter>.md`, served by `/api/learn` like the indicators' pages (`app/api/learn.py`) and
  shown by `LearnPage` (Markdown and KaTeX). The Learn drawer gets a Guide part with the chapters in order, next to
  the indicators. Links into the indicators' learn pages instead of repeating them.
- **Context help:** a `?` icon button in each panel's and dialog's header (tooltip "Open its guide section"), which
  opens the drawer at that section's anchor. One shared component; the anchor is a prop.
- **Each section's shape:** what it is for (one or two sentences); the controls, one line each, in the order they
  appear on screen; how to use it (a short numbered how-to where there is a workflow: building a strategy, running a
  backtest, starting the backfill); what it does not tell you; links (learn pages, related sections).
- **Screenshots:** `scripts/guide-shots.ps1` and `.sh` run `e2e/guide-shots.spec.ts` (skipped unless
  `GUIDE_SHOTS=1`) against the E2E fixtures (the same servers as `npm run e2e`); it writes `docs/guide/img/*.png` at 1280 px and deviceScaleFactor 2, the default dark theme. They are
  regenerated in every UG round and committed. CI checks that every image a page names exists, not the pixels (fonts
  differ between machines: `synthetic.spec.ts` overflows here by 12 px and not in CI).
- **The coverage test** (`e2e/guide-coverage.spec.ts`): it walks every view, sidebar tab, dialog and menu, and
  collects the accessible names of the buttons, tabs, menu items and form fields. It checks them against
  `docs/guide/controls.json` (name → section anchor) and fails on:
  - a control with no entry;
  - an entry with no control (a stale line);
  - an anchor that no page has.

  Names that carry data (a symbol, a price, a date) are matched by patterns kept in the same file. A unit test checks
  the other way: every anchor in `controls.json` is a heading in `docs/guide/`.
- **A new rule for every later round** (`CLAUDE.md` §9 and §11, added in UG0): a round that adds or changes a control
  updates its guide section, `controls.json` and the screenshots; the Definition of Done gets a line for it.

## Rounds

| Round | Content | Size |
|---|---|---|
| UG0 | The frame: the Guide part of the Learn drawer, the `?` button, `docs/guide/` and its index, the screenshot script, the coverage test (with every current control listed as "to write", so it passes from day one and each round removes its share), the DoD rule. Chapter 1, **Getting started**: install, the desktop shortcut, update, Alpaca keys, `OFFLINE`, the four views in one page | M |
| UG1 | **The chart**: the top toolbar (symbol, compare, intervals, chart types, indicators, alerts, replay, undo, layouts, settings, screenshot), the drawing toolbar, the bottom bar (ranges, time zone, %, log, auto, ADJ, ETH, SPR, the live badge), legends, the Data window, several charts at once, layouts and watchlists, keyboard shortcuts and the command palette, Appearance | L |
| UG2 | **Indicators and analysis**: adding and setting an indicator, panes and levels, the indicators dialog; how to read each family (links to the 42 learn pages); the analysis tabs: Statistics, Forecast, Volatility, Trade plan, Risk (VaR, ES), Regime, News; what each does not say | M |
| UG3 | **Data**: Yahoo, Alpaca and the fixtures; the Data quality tab, the backfill queue, corporate actions, live prices, seconds and the spread pane, extended hours, crypto, auctions and halts, order flow; the scripts (collector, backfill, probes) | M |
| UG4 | **Strategies**: the four trader profiles; building a strategy (the calendar and rule editor, plain words through Claude, a Python file in `strategies/`); a backtest (costs, sizing, early exits); Evaluate (sweep, walk-forward, luck, Deflated Sharpe); a watchlist run, the screener and the backtest by sector; the leaderboard, Research and Ideas; replay and practice; the limits (overfitting, survivorship, costs) | L |
| UG5 | **Markets, Research and the Planner**: the market overview (tiles, map, movers, breadth, news, macro); Research by sector (returns, relative strength, correlation, rotation, breadth); the Planner (home vs market, withdrawals, synthetic symbols) | M |
| UG6 | **The paper agent**: written inside each AG round (AG0 to AG8, `docs/PHASE5_PLAN.md`) as its part of the DoD; UG6 is the closing pass once AG2 has the recommendations and the paper accounts running: how to start the agent, read a recommendation and its evidence, follow an account's profit and loss, and what "paper only" means | M |
| UG7 | **Closing**: troubleshooting (keys, Smart App Control, ports, an empty chart, a stale series), FAQ, a glossary, the full shortcuts table; a read-through of the whole guide and a link check; the coverage test with no "to write" left | S |

### Models

| Round | Needs | Recommended model (effort) | Economical model (effort) | What the economical one risks |
|---|---|---|---|---|
| UG0 | — | Opus 5.5 (high) | Sonnet 5.5 (high) | A coverage walk that misses controls shown only in some states, or flakes in CI |
| UG1 | UG0 | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | A line that repeats the tooltip instead of what the code does |
| UG2 | UG0 | Opus 5.5 (medium) | Sonnet 5.5 (high) | A wrong statement of what a statistic means (VaR, a forecast's interval, HAR-RV) |
| UG3 | UG0 | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | A wrong delay or source (SIP's 15 minutes, provisional bars, a coin's minute) |
| UG4 | UG0 | Opus 5.5 (high) | Sonnet 5.5 (high) | Saying a backtest proves more than it does (overfitting, Deflated Sharpe, costs) |
| UG5 | UG0 | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | The Planner's mortgage and tax assumptions stated loosely |
| UG6 | AG2 | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | Wording that reads as advice, or as if orders were sent anywhere |
| UG7 | all | Sonnet 5.5 (medium) | Haiku 5.5 (high) | Terms used two ways across chapters, missed in the read-through |

UG1 to UG5 and UG7 need no particular order after UG0; UG6 follows the AG rounds. The guide describes the app as it
is: a round never documents a control that does not exist yet.

## Risks

- **Drift:** the guide goes stale as the app changes. The coverage test and the DoD rule are the answer; the
  screenshots are regenerated per round rather than compared pixel by pixel.
- **Size:** "every button" is a few hundred lines. The one-line-per-control shape keeps it readable; the concepts go
  in their own short paragraphs.
- **The coverage walk** can miss controls that appear only in some states (an error, a running backtest). Those are
  listed in `controls.json` by hand, marked `manual`, and the test only checks that their anchors exist.

## Open questions (resolved in UG0's session, 2026-12-02)

- The phase's id: **PU** (the user).
- The `?` button: only on the larger panels, the sidebar tabs, the dialogs and the views, and only where a section
  exists (the recommendation the user asked to follow). Markets, Research and the Planner get theirs with UG5.
- The walk (`e2e/guideWalk.ts`) reaches the chart view, its menus and dialogs, every sidebar tab and the other
  views' tabs in their first state; each round extends it, or lists `manual` entries, for the states of its own
  screens (a running backtest, an error, a selected row).

## UG2 and UG3 (2026-12-02, one session)

The user's answers before the work:

| Question | Answer |
|---|---|
| The walk and the drawing-fed tabs | Extend the walk: it draws a Statistics range and a Trade plan, collects them, then undoes both |
| The per-symbol keys of the Backfill and Corporate-actions tables | Patterns (`^… › Backfill › [^›]+$`), not one key per symbol |
| Screenshots | The Indicators dialog, Statistics, Trade plan and Risk, Data quality and the Backfill |
| The indicator families | A paragraph and a list per registry category, each name a `learn:` link |

Decisions taken on the way (the user asked for no further questions):
- The analysis tabs' controls folded under **Details** are walked with the Details open; the indicator settings of
  any indicator match one pattern (`^Chart › (?!Bar replay)[^›]+ › `).
- The family heading is **Volatility indicators**, so the Volatility tab keeps the anchor `#volatility`;
  `test_guide.py` now fails on two headings of one chapter with the same anchor.
- Every claim about a statistic was checked against `backend/app/analysis` and the docstrings, not the tooltips;
  every source and delay against `backend/app/data` and the ADRs the round names.

Corrections to the UG1 chapters: Alpaca needs `alpaca` in `DATA_PROVIDERS` (not only the keys); offline mode serves no
bars until `make-fixtures.ps1` has run (only the macro snapshots are committed); the corporate-actions badge marks a
disagreement between Alpaca and Yahoo; `alpaca-probe.ps1` checks REST only.

UI text the code contradicts, left as it is (the guide follows the code; a separate task):
- The provisional-bar tooltip (`ChartArea.tsx`) says SIP is 15 minutes behind; the code cuts at 16. Its coin
  variant says a provisional minute has no volume.
- The SPR button's disabled tooltip names US stocks and ETFs only; coins have SPR too.
- The Backfill note says "+1m" while its column reads "1m to 2016".
- `.env.example` lists Twelve Data, Massive and Stooq keys that no provider reads.
- `backfill.ps1`'s description leaves out auctions and news.
- The README says 97 symbols; the universe has 100.

## UG4 and UG5 (2026-12-02, one session)

The user's answers before the work:

| Question | Answer |
|---|---|
| UG5's chapters | Three: `markets.md`, `research.md` and `planner.md` (the synthetic symbols in the Planner's) |
| Claude's states in the walk | Stubbed with `page.route`, as `strategy.spec.ts` does (`claudeOn` in `e2e/fixtures.ts`) |
| Screenshots | The backtest and Evaluate, the leaderboard, a watchlist run by sector, Markets, Research's rotation and the Planner's Compare |
| UI text the code contradicts | Recorded below, not fixed |

Decisions taken on the way:
- The walk now runs a backtest and its results panel, Research and its explanation, a sweep, a walk-forward, the luck
  check, a watchlist run with its portfolio and sectors, the screener, a practice session, a Python file, a small
  Position leaderboard (B7a runs Long-term), the synthetic symbol dialog kind by kind, and every Planner side's runs
  on the E2E data (AAPL, the historical paths, a 2010 start). It saves no strategy, hides the ideas and deletes
  the practice session its runs keep (also when it fails), so the specs after it see no new idea card; the trial
  counts, the hidden ideas (still counted as tried) and the Position leaderboard run stay. It takes about four
  minutes.
- Repeated rows (the rule editor's rows, the trades, the leaderboard's families, the ideas, symbol rows, the
  Planner's assets, deposits, tracks and brackets, the Markets and Research tiles and cells) are patterns, each
  anchored to its container.
- Only states the walk cannot reach on the E2E data are `manual`: Claude's answers, a saved strategy's or table's
  delete, a leaderboard run in progress, the Planner's error fixes and saved scenarios, the synthetic edit dialog.
- The views' `?` follows the tab on screen (`GUIDE` maps in `PlannerPage.tsx` and `ResearchPage.tsx`); Markets has one.
- Every fact was checked against `backend/app/backtest`, `backend/app/planner`, `backend/app/analysis/sectors.py`
  and the ADRs the round names, not the tooltips. The purchase-tax brackets and the betterment ceiling cite the Tax
  Authority's directive 1/2026; the 25 % rates, the linear split and the rent-tax default cite nothing, and the
  first-in first-out order rests on secondary sources: the chapter says so.

UI text the code contradicts, left as it is (the guide follows the code; a separate task):
- Strategy: "fills at the next open, under the cap" (calendar rules fill on the same bar; exits are not capped);
  "Also exits on the other side's entry" (it may hold); Day's "flat at the close" (not for futures or currencies);
  "HAR, from the daily bars" (it is fitted on the decision bars); the HAR-RV title leaves out coins; "(once its bar
  has closed)" (a daily or longer context arrives on the next period's first bar). The tab sends the quoted spread
  while the API's default is off; the editor has no exit-level controls; `decide_after` and the reversal window
  have no control.
- Evaluate and ideas: the idea card's "the results Claude saw" (Claude never sees an idea's results); "No luck check
  on minute bars" also holds for 1h; the learn page's "no cost" changes the commission only; the leaderboard's "seen
  only by the chosen model" (saved rows also run on the holdout); the hv_percentile description's "past year" (252
  decision bars, ≤); the PBO's "median" (the code counts strictly below); the replay error text; the Evaluate note
  that an idea is always saved; the Research note's N counts the symbol itself; the walk-forward's window lengths
  vary; the Deflated Sharpe is a ratio on the leaderboard and a percent elsewhere.
- Markets and Research: the Map note's "its ETF" (Tel Aviv shows the TA35 index); "a plain tile has no history that
  far back" (also no bars yet, or exactly 0); the Returns footer's "a member against its ETF" (Tel Aviv against
  TA35); the survivorship wording assumes a sector (also shown for Tel Aviv 35); Breadth's "all the stocks" is the
  55 US stocks; "the other markets' indexes" adds TA35 only; the Rotation note's "average" is an EMA; "last close"
  may be the day's bar still forming.
- Planner: the percent rule's "the withdrawals alone never empty the account" (1,200 % a year does); the "Fees paid"
  card leaves out the management fee it includes; the sale "before Sold on" is on or before; the Withdraw option
  "25% of the real gain" also applies the linear split before 2014.

## UG6 and UG7 (2026-12-03, one session)

The user's answers before the work:

| Question | Answer |
|---|---|
| UG7's chapters | Two: `troubleshooting.md` (troubleshooting and the FAQ) and `reference.md` (the glossary and the shortcuts) |
| The Agents walk | Full: the synthetic symbols and a Long-term model; a board with its tickets and a past day; a paper agent's replay, run; an account started, **Update now**, Pause and Resume, Reset's and Retire's questions, retired and shown under **Earlier accounts**; cleaned up in `finally` |
| Screenshots | Four: a board with a ticket, an account with its curve, a paper agent, the **Start an account** panel |
| A guide paragraph the code contradicts | Fixed in the guide, by the code, and recorded below; UI text is only recorded |
| The shortcuts table | Built from the code (`components/shortcuts.ts`, the dialog's registry) and kept so by a test (`shortcuts.test.ts`); `chart.md`'s table moves to `reference.md`, which the dialog's `?` opens |
| The FAQ and the glossary | The FAQ from the decisions in HANDOFF and the ADRs; a glossary of the guide's own terms (the indicators' terms stay in the learn pages' glossary) |

Decisions taken on the way:
- `e2e/agentModel.ts` holds the model the Agents specs and the guide share: three synthetic symbols, a Long-term
  leaderboard run on them, a saved row (`saveEdgeModel`: the best row that beats buy-and-hold), and `removeModel`,
  which deletes every agent and account, the model and the symbols, and fails when a delete does.
- The walk's Agents part runs last, after the Planner; the coverage test's limit is 15 minutes.
- An account started from the panel is flat until the next session, after the E2E data, so it has no curve. The
  account picture uses an account made through `POST /api/agents` with the panel's definition and a start on
  3 Jan 2005 (at that day's Bank of Israel rate), run at once (`guide-shots.spec.ts`, `pastAccount`).
- The tickets, the paper agents and the profile cards carry data in their names: patterns. No Agents control is
  `manual` any more.
- `test_guide.py` now refuses "todo" (every section must be a heading) and checks a chapter's own `(#anchor)` links.

The read-through of the whole guide (UG7), fixed in the guide by the code:
- Stale after AG1a–AG2: getting-started's "four views" (now five, with Agents and links to the new chapters);
  chart.md's Agents line left out the accounts; `app.db`'s contents (data.md, getting-started) left out the
  strategies, research, ideas, trials, practice, scenarios, synthetic symbols, leaderboard runs, agents, accounts and
  journals; the Strategy tab's rules in words left out "Enters with …" and "Then …"; an entry order is "valid for
  the day", not "good for the session"; the `ANTHROPIC_API_KEY` row left out Explain in words and Claude's families;
  the book icon is not the last of the rail (Calendar is).
- Contradicting paragraphs: "each view keeps its state" (only the chart does; the other views mount afresh, as
  their chapters said); the Strategy tab is in the **Strategy** group, not Analysis; a ticket's "In-sample" covers
  the holdout because the model was checked on it, though the holdout took no part in its choice (both places now
  say "chosen and checked on"); a backtest's capital is in the symbol's currency (the glossary said dollars); a
  ticket's "No size" also comes from a size by volatility or by risk.
- Terms used in two or more meanings are listed with each meaning in the glossary: Account, Board, Calendar,
  Equity, Forecast, Forward, In-sample, Model, Position, Provisional, Replay, Research, Session, Side, Stop.
- No broken link: every `learn:` link, cross-chapter anchor and picture resolved; `test_guide.py` now also checks a
  chapter's own `(#anchor)` links.

The three UI texts UG7 found contradicting the code (the shortcuts dialog's redo and `Cmd`, a ticket's "No size",
the **Amount ₪** field's width) were fixed in AG3 (2026-12-03).

## AG8's read-through of the paper agent's chapter (2026-12-04)

`agents.md` read whole against the code after AG3–AG7 (the user's answers 121, 122 and 129, `docs/PHASE5_PLAN.md`),
with the FAQ in `troubleshooting.md`, the glossary in `reference.md` and every link into `agents.md` from the other
chapters, `controls.json` and the frontend. Fixed in the guide by the code:
- Stale after AG4–AG7: the intro's "every number here is the backtest engine's" (the band, the filter and Claude's
  words are not; now the orders, fills and profits are, and the statistics are measured on them); the Accounts tab
  "one account a profile" left out the portfolios; "while ChartLab runs" for the scheduled board and **Update now**
  (any backend: the hidden one too, `AgentService`); the glossary's "forward record, its tickets scored after they
  were made" (AG5: the symbol's closed trades in the profile's live account, `TicketView.forwardText`); the limits'
  "as it did before AG4" (a round's name, now what it means).
- Contradicting paragraphs: the board's **Model** "reads the newest" against the scheduled board, which reads the
  account's (`AgentService._read`); an account's band "beneath" its curve against "also on the curve" (it is drawn on
  it, `AccountDetail`'s `EquityChart band`); a portfolio's header shows its weighting, not each model's weight
  (`AccountDetail.WEIGHTS`); "confirmed by name" for **Retire** and **Delete** (a question that names it, no name
  typed, `ConfirmDialog`).
- Wrong or missing facts: the reconciliation runs once a day for an account only, a forward paper agent's on
  **Reconcile now** only (`AgentService.reconcile_due` skips agents with no account), and the band's note is an
  account's only; a kept Why is shown again with the numbers of when it was made, and no **Explain** is offered for
  it (`TicketWhy`, `useSavedWhy`); the kill switch acts on final bars only (`runner.py`); a board's EV pays the
  default commission and no slippage (`recommendations.py`, `BacktestSettings`); the start panel's side at first is
  the newest model's that beats buy-and-hold, and **Amount ₪** comes before the limits (`StartAccountPanel`); the
  ticket's "None: the order closes the position", "No new size" and "Its trades are being walked", and the filter
  curve's **Scale**, were not described; the hidden backend's messages go to `data\agents-background.log.err`
  (`agents-background.ps1` redirects stderr there; `logging.basicConfig` writes to stderr).
- "The background backend" became **Running the live accounts**, step by step (the keys, the accounts, the task and
  its hours, `-At`, `-Hours`, `-Remove`, the desktop shortcut, checking that it ran, backups and a restore, a computer
  off or asleep, updating), each step checked against `scripts\` and `app.agent`. The anchor
  `#the-background-backend` is gone: its two links (`troubleshooting.md`) now point to `#running-the-live-accounts`;
  nothing else named it.
- Learn pages linked (answer 121): `learn:paper-trading` (the evidence, the Evaluation), `learn:reading-a-recommendation`
  (Reading a ticket), `learn:backtest-vs-live` (Reconciliation), `learn:risk-limits` (the recommended portfolio, the
  limits), `learn:meta-labeling` (the meta-label filter).
- FAQ: an account that did not trade yesterday, a late decision (two minutes, and why Position and Long-term are
  rarely late), an account against its backtest, after the kill switch, "Not enough yet", a ticket with no filter
  line, Claude off, a hypothesis that waits; troubleshooting: the background task does not run.
- Glossary: Band, Calibration, EPV, Evaluation, Filter, Hypothesis, Incubation, Kill switch, Limits, Meta-label
  filter, Portfolio, Pre-registration, Purge and embargo, Reason, Reconciliation, Record, Review, Risk parity, Why;
  new meanings of Account (portfolios), Deflated Sharpe (one trial), Forward (four), Late (a reconciliation's kind
  and reason), MinTRL (the Evaluation's), Model (the filter's, the Reviews tab's), Stop (a daily loss stop,
  **Stopped**) and Trial (hypotheses, the filter).
- No broken link: every link into `agents.md` (the other chapters, `controls.json`, `AgentsPage.tsx`'s `GUIDE`)
  resolves; `test_guide.py` passes.

Left for the user's decision (UI text or another chapter contradicting the code; not changed):
- **A kept Why cannot be asked again.** The backend explains a ticket again when its facts changed
  (`api/why.py`, `explain_ticket`), but the tab shows the kept one and offers no **Explain** once one exists
  (`TicketWhy.tsx`; `useSavedWhy` reads it whatever the facts): a held position's change, for example, stays as it was.
- **A forward paper agent's Reconciliation** says "it runs once a day, 16 minutes after a session closes, or now",
  and **Reconcile now**'s tooltip "it also runs once a day" (`ReconciliationTab.tsx`): only an account's runs by
  itself (`AgentService.reconcile_due`).
- **A restore in the task's hours:** `restore.ps1` stops the hidden backend, but `agents-background.ps1` starts it
  again within a minute while the restore waits for its answers (it reads no PID of the restore); `data.md`'s "the
  scheduled task starts it again" does not say so. The guide now says to run `install-agents.ps1 -Remove` first.
- **`getting-started.md`'s `ANTHROPIC_API_KEY` row** names the Strategy tab only; the Agents view's **Explain** and
  **Reviews** need it too.
