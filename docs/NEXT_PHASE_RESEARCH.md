# Research for the phase after XY — five new directions

- Status: research, 2026-12-17. The user picked proposals 1, 2, 8 and 13 and the defect of section 7 the same day:
  [AB_PLAN.md](AB_PLAN.md) (Phase AB). The rest is not planned.
- Asked for by the user on 2026-12-17: one more deep research "from other directions", for a phase of upgrades after
  Phase XY, taking all of XY (XY1 to XY17, [XY_PLAN.md](XY_PLAN.md)) as built.
- Earlier research mined TradingView's feature list, trading journals, the quant literature, open-source peers and
  the Day Trader pack. This one looks from five directions those did not take: the app as a device under test, the
  platform itself, the Israeli household, an institution's portfolio desk, and the person in front of the screen.
- Paper only, not financial advice (CLAUDE.md §10). No proposal touches a broker, an order or a credential, sends
  market data to Claude, or acts on an alert. Every proposal that needs a new dependency, a new data source or the
  reopening of an earlier decision of the user's says so on its line.
- Ideas the user already turned down or deferred are not proposed again (seasonality, volume profile, options,
  fundamentals, FRED, lead-lag, a mobile layout, Pine Script, inbound Telegram commands and the rest of the lists in
  NT_PLAN, QB_PLAN, LP_PLAN and TRADINGVIEW_RESEARCH §2.9). Three proposals do reopen a decision; they are in
  section 6, apart.

## How to read a proposal
**Size** is S, M or L as in the earlier plans. **Needs** names the XY round a proposal stands on ("—" means it can
be built today). **Checked** says what stands behind the evidence: *measured* (a number taken from the repo, CI or
a probe on 2026-12-17), *read* (the code or a fetched source was read), *unverified* (a search summary or memory
only; to be checked against its source before any code).

## 1. The app as a device under test
The baseline is Review 3 (2026-11-30, [REVIEW3.md](REVIEW3.md)). Measured on 2026-12-17:

| | 2026-11-30 | 2026-12-17 |
|---|---|---|
| `backend/app` lines | 35.8k | 98.7k |
| Frontend lines | 62k | 148.5k |
| Backend tests | 4,322 | 12,820 |
| E2E specs | 11 | 54 |
| API operations | 94 | 259 |
| The gates job in CI | 16 to 22 min | 57 min on ubuntu, 87 min on Windows |
| `engine.run`, McCabe complexity | 71 | 123 (552 lines) |

Of about 300 push runs, about 200 were cancelled, 58 passed and 41 failed. 94 of 205 commits ran CI twice, on
`main` and on a `claude/*` branch with the same SHA. Of 24 failed runs read one by one, 12 were tests that depend
on the machine (6 of them an exact float snapshot across CPUs), 9 were a static gate (lint, format, types) found
red after about 50 minutes because the gates run in sequence, and 3 were real failures. Line and branch coverage is
96% on ubuntu with no floor; the frontend has none. About 937 tests skip in CI: about 875 need the real fixtures,
48 are TradingView cross-check values of which none is filled, 13 need Alpaca recordings.

1. **A fast gate.** A static job of its own (about 5 minutes) so a lint failure is known at once; pytest split into
   shards by folder as parallel jobs; no second run for a SHA that `main` already runs. S to M. Needs —. Measured.
   This does not need `pytest-xdist`, which the user declined on 2026-11-30 when pytest took 13 minutes.
2. **Determinism by construction.** A Hypothesis profile for CI with `derandomize` (today's profile, `chartlab`,
   only sets `deadline=None`), with the random exploration moved to a nightly run; budgets on counted work in place
   of the 29 asserts on elapsed time (24 files); a scan that fails on an exact float snapshot; a register of the
   known flakes with their cause. M. Needs —. Measured.
3. **Coverage that measures something.** A functional coverage model of the backtest's fill rules through
   `hypothesis.event()` (not used anywhere today): a 30-bin cross was hit 28, 23 and 23 times under three seeds, and
   a stop entry with a bar-count life never filled under two of the three. Then the tax engine. With it, a
   `fail-under` floor that only rises. Mutation testing of the numeric cores is an option on top: `mutmut` 3.10, a
   **new dev tool**, nightly on ubuntu only. M to L. Needs —. Measured.
4. **Acceptance closure.** A register that maps each demo step to its proof: a test id, a probe on the user's
   machine, or "a human looks". There are 616 steps in HANDOFF and 540 in the history, and 10 phases wait for
   their demo; 270 of the 373 steps that quote an exact UI string already have that string in a test. M to L.
   Needs —. Measured. It changes the demo rule of CLAUDE.md §9, so it **needs the user's decision**.
5. **The API fuzz as a standing test.** Review 3's V4 fuzz ran once over 94 operations and its script was not kept;
   a standing test over all 259 (no 500, problem+json on every error, no key in a response). M. Needs —. Read.
6. **Frozen means frozen.** An agent's hash holds neither the indicators' versions nor the bar window by date
   (PHASE5_REVIEW "Open" 3 and 4): a later indicator fix changes what a frozen agent would have done. S to M.
   Needs —. Read. (Open 3 is done: ADR 0330, 2027-01-01. Open 4 is not.)

Kept out: one ledger of golden numbers with waivers in place of the 92 `*_before.json` fixtures (5.3 MB, 16 RECORD
switches), and a weekly real-data lane for the skipped tests. Both are housekeeping that can ride with proposal 2.

## 2. The platform itself

7. **One process at run time.** The desktop shortcut runs Vite's dev server every day (`scripts/dev.ps1:92`, 763
   modules unbundled, React StrictMode) and, by design, takes over from the background backend on every open
   (`dev.ps1:36`), which costs the paper service a restart each time. The backend would serve the built
   frontend (`main.py` mounts no static files today), the dev server staying for development. M. Needs —. Read; the first paint was not
   measured, the first chunk of a trial build is 1,795 kB.
8. **An upgrade safety net.** `app.db` has no schema version and no migration path: 31 `CREATE TABLE IF NOT EXISTS`,
   and the only `ALTER TABLE` renames the bar cache's tables when it is cleared. XY12 puts the real portfolio's
   records in that file. Proposed: a version stamp, old `app.db` fixtures of each phase opened in CI, a backup
   before a new version's first start, `scripts/rollback`, the commit in Settings › About. M. Needs —. Read.
9. **Nothing fails silently.** Two parts. A Status page: every background service (at least 18 thread sites in 17 modules),
   its last run and last error, rotating log files, a read-only self-test; today `/api/health` is minimal and the
   background backend's errors go to one file no screen reads. And an activity log: `uiStore.ts:167` holds one
   message slot for about 110 call sites, an Undo lives only while its message shows, and a failed background run
   leaves no trace on screen (a nightly Relations or Ranking failure is one `logger.exception`). M to L. Needs —.
   Read.
10. **A data audit with repair, and a restatement journal.** Missing sessions against the calendar (in the ROADMAP's
    backlog since R5), 5m bars summed against the daily bar, Yahoo's daily close against Alpaca's, a stale symbol;
    a Repair button that queues a backfill; an integrity check and `VACUUM` of `bars.db`. With it an append-only
    record of every change to cached history (a split or dividend factor, a provider's correction): `bar_service`
    replaces the cache on a mismatch and logs nothing. M. Needs —. Read.
11. **Fold a pane, select a line by a click.** Two chart gestures. `IPaneApi.setVisible` (fold or maximise an
    indicator's pane) is new in Lightweight Charts 5.4.0, published on 2026-12-09; the app has 5.3.0, so this part
    is an upgrade. Selecting an indicator's line by a click needs none: `hoveredSeries` and `hitTestTolerance` are
    already in the installed typings. S to M. Needs —. Read: both typings files compared on 2026-12-17.
12. **A second window that follows the first.** A chart window on another monitor that follows the symbol of the
    main one (`BroadcastChannel`). M. Needs —. Risk: the browser's limit on SSE connections over HTTP/1.1.

## 3. The Israeli household
Probes on 2026-12-17: Yahoo serves Tel Aviv ETFs, priced in agorot, from 2019-08, with about 18% of days unpriced
(`KSM-F74.TA`, `HRL-F2.TA`, `TCH-F1.TA`, `MTF-F23.TA`, the hedged `MTF-F52.TA`, `HRL-F4.TA`, `MTF-F115.TA`,
`TCH-F91.TA`); the bond indices have no history there. The Bank of Israel's SDMX has the zero curve from 2008, the
Makam yield daily from 1992, breakeven inflation and more currencies; the app reads 12 series of its 43 dataflows.
`data.gov.il`, Gemel-Net, `btl.gov.il` and `tase.co.il` are outside the session's network.

13. **Tel Aviv ETFs and bond funds as symbols.** About 15 of them in the universe (the agorot unit and the unpriced
    days handled), and a "find a Tel Aviv security" search. Without them XY12's ledger keeps an Israeli holding
    only "with the user's own prices", so XY13 to XY15 cannot value or measure it from bars. M. Needs —. Measured.
14. **The shekel curve in Macro.** The zero curve, Makam, breakeven inflation, EUR and GBP; Makam as the shekel
    cash asset and risk-free rate; a bond-yield anchor for the mortgage's variable track (ADR 0020 notes today's
    limit). S to M. Needs —. Measured. The anchor **moves Planner numbers**, so it needs the user's decision.
15. **The mortgage on the way.** Prepay or refinance against investing the same money, with the early-repayment
    fee of the Bank of Israel's Order. M. Needs —. Read in translation; the Order's formula itself is unverified.
16. **Hedged against unhedged.** For a shekel investor: the same index with and without the currency (S&P 500,
    2020 to 2026: ×1.96 hedged, ×2.26 unhedged; 2022: −21.8% against −7.7%), the currency's share of the
    portfolio's variance, the hedge share of least variance. S to M. Needs 13 and XY13 (which already splits the
    *return* into prices and the dollar's move; this is the *risk* side). Measured.
17. **Goals.** Dated lump sums on the real portfolio (a car, a wedding), the probability each is paid, the deposit
    that reaches a level. M. Needs XY16. Read.
18. **A year-end loss-harvest list.** The open positions whose sale would offset the year's realised gains, with
    the tax saved (`capital_gains.set_off` exists). XY15 shows the realised side only. S. Needs XY15. Read.
19. **A liquidity ladder of net worth.** When each shekel can become cash, after tax, fees and locks (a study
    fund's lock, RSU vesting, the 24 months of section 102, a forced sale of the apartment); today's
    `LiquidityOut` has two buckets. M. Needs XY16. Read.

A side finding: the gov.il PDF folders are reachable from a session (14 cited URLs answer; the 2026 withholding
booklet matches `income_tax.py`), so part of ES7's check of the 31 `verified=False` tax facts can run in a session.

## 4. An institution's portfolio desk

20. **Performance attribution.** Each holding's and group's contribution in shekels; the allocation and selection
    effects against the user's own XY14 targets (Brinson-Fachler); the "trading effect", the real portfolio against
    the one frozen at the period's start, with a bootstrap interval; tracking error, information ratio, up and down
    capture. M to L. Needs XY13 and XY14. Brinson-Fachler is **unverified** (a search summary). Risk: noise with 5
    to 15 holdings.
21. **Risk that is tested.** Stress tests of the holdings and of net worth: historical episodes (2008, March 2020,
    2022), shocks carried through the covariance (SPY −20%, USD/ILS +10%), and a reverse stress test (the smallest
    shock that loses a stated amount). And a backtest of the portfolio's own VaR: Kupiec, Christoffersen and
    Acerbi-Szekely exist for one symbol in `analysis/risk.py`, and XY15 shows a portfolio VaR nothing checks. L.
    Needs XY15 and XY16. The reverse stress test's closed form is **unverified**.
22. **A research log with a graveyard.** One timeline over every engine that tests something (backtests, sweeps,
    ideas, the leaderboard, event studies, the agent's candidates, the ETF lab), each with a decision (adopted,
    rejected, parked) and a reason, and the user's own base rate: how many survivors held up afterwards. With it a
    registered run: the hypothesis, the metric, the threshold and the stop rule written and hashed before the run.
    M to L. Needs XY2. The pre-registration protocol (Arnott, Harvey and Markowitz) is **unverified**.
23. **How much evidence is enough.** A power calculator (60% against 50% needs about 150 trades; today only the
    minimum track record exists, `evaluation.py:123`), and confidence sequences for the records read every day
    (follow-ups, paper trades, the journal) with a keep going / retire / graduate state. numpy only. M. Needs —.
    Read.

## 5. The person in front of the screen

24. **Forecast drills.** A calibration trainer on blind past charts: a random past window, the symbol and dates
    hidden, one defined question (the target before the stop within 10 bars?), then the outcome with the Trade
    plan's own probability and the base rate. Scored by Brier against the constant and against the model, apart
    from the live journal. Practice mode scores orders with the symbol in sight; the journal's decision is disabled
    in replay. M to L. Needs —. Read. The size of the training effect in the literature is **unverified**.
25. **A Today page.** What changed in the user's own things since the last look: fired alerts, follow-up
    check-ins, paper fills, journal outcomes that closed, today's and tomorrow's calendar, proposals that wait,
    data problems. The pieces exist as separate messages. Not the declined "What's new" (an app changelog). M.
    Needs —. Read.
26. **Ctrl+K finds everything.** Settings, the 23 page tabs, saved things, journal text, the body of the learn and
    guide pages, and the 1,575 controls of `controls.json`. Today it finds symbols, indicators and actions. S to M.
    Needs —. Read.
27. **Quiz cards and spaced review on the learn pages.** Numeric cards computed by the registry's own functions,
    predict-then-reveal on the 27 replay cards, the glossary's 82 entries. A Leitner ladder needs no dependency;
    `fsrs` 6.3.4 would be a **new dependency**. M to L. Needs —. Read.
28. **My rules.** A personal rulebook: expressions that must hold on the decision's bar, or ticked items; frozen
    with each decision; kept against broken, with intervals. Today a decision records only `block` and `size`
    (`api/journal.py:210`). M. Needs —. Read.
29. **A periodic review: write first, then reveal.** The user writes the week first; then the page shows it (closed
    decisions, rules broken, calibration, follow-ups, the paper accounts against their band), with one to three
    intentions shown back next time; a monthly page of the portfolio beside it. Pulled, never pushed. S to M. Needs
    XY4 and XY13. It touches answer 39 of PHASE5_PLAN ("no periodic summaries", said of boards and notifications),
    so it **needs the user's decision**.

## 6. Proposals that reopen an earlier decision
Listed because the ground changed since the decision; each is the user's call.

30. **A pension fund as a fourth vehicle,** with its annuity and its tax. L. Phase M left pensions out (M5, q6 "the
    three", q13 no actuarial factor; `income_tax.py:195`). What changed: XY's net worth lacks the largest savings of
    most households, and XY12's open question already asks about pension accounts with manual balances.
31. **My funds against their peers.** A study or provident fund's percentile in its class over 1, 3 and 5 years, the
    fee against the median, and whether past rank predicts later rank. M. A **new data source** (Gemel-Net through
    `data.gov.il`); its fixture must be recorded on the user's machine. Phase M listed a specific fund's track
    record as out of scope.
32. **A user's indicator as a Python file, checked like a DUT,** with a Verification page that shows the scoreboard
    (3,208 rows today, shown nowhere). L. The plugin API was deferred on 2026-11-24.

Dropped during the research: a `USR:` symbol from the user's CSV (XY12 already keeps own prices), Renko and other
bar types, an installer, a household budget, child savings, single bonds, a Claude-written monthly narrative, extra
ratio packs, onboarding and tips.

## 7. A defect found on the way
**The chart's PNG snapshot holds no drawings.** `ChartEngine.snapshot()` (`frontend/src/chart/ChartEngine.ts:1114`)
calls `takeScreenshot()` with no argument, and the library's first argument, `addTopLayer`, defaults to false ("if
true, the top layer and primitives will be included"). The drawing layer is a primitive with `zOrder: 'top'`.
Checked on 2026-12-17 with a temporary E2E spec: three horizontal lines drawn on AAPL and visible on screen,
"Download PNG" before and after, byte-identical files. The forecast fan, the equity marks and the replay layer are
also `zOrder: 'top'`, so they are inferred to be missing too (not tested). The fix is `takeScreenshot(true, false)`
with a pixel test; the installed 5.3.0 already has the argument, so it needs no upgrade. XY3's printed report is
not affected (it prints SVG charts, not the snapshot).
