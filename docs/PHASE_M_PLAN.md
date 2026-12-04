# Phase M — Israel's money: rates, inflation, tax and retirement; and keeping the data safe (plan)

- Status: **done** (2026-12-04): M0 to M8 done (ADR 0091, 0093, 0096, 0099, 0102; the review in
  [PHASE_M_REVIEW.md](PHASE_M_REVIEW.md); M8 the review's decisions), asked for by the user on 2026-12-03 from the list of directions given after
  Phase PU closed: items 8 (rates and inflation), 9 (tax across the years and the savings vehicles), 10 (retirement in
  two phases), 13 (E2E on Windows) and 14 (backup and restore). Rounds M0 to M7; sizes and models in [Rounds](#rounds).
  One round per session unless the user decides otherwise. It runs beside Phase 5 (AG3 to AG8): no round of either
  needs the other.
- Not advice. Every tax and pension number names its source (law, Tax Authority directive or Capital Market
  Authority circular, with the date it was read), as the Planner's purchase-tax tables do
  (`backend/app/planner/tax_presets.py`). No wording that tells the user what to do with their money; the app shows
  what each choice leads to under its stated rules.

## What exists already (so the rounds do not rebuild it)

- **Macro series** (`backend/app/macro/series.py`): the CPI (CBS), the Bank of Israel rate, USD/ILS, the dwelling
  price indexes and the new mortgages' average rates, fetched from the Bank of Israel's API, cached, with committed
  snapshots in `backend/fixtures/macro` (`scripts/make_macro_fixtures.py`).
- **Markets → Israel**: the Bank of Israel rate, the CPI's change over 12 months and USD/ILS, each with its previous
  value. No history and no chart.
- **Planner → Market**: deposits (one-off and recurring, CPI-indexed), fees, and taxes **once, at the end** (gains on
  the nominal, real or currency-indexed cost; dividends taxed when paid).
- **Planner → Withdraw** (Phase J): a fixed or a percent rule, the real-gain tax with a loss carried from earlier
  months, the depletion month, many realizations (history, reversed months, synthetic), the "still paying" curve and
  the sustainable amount. That is the probability of running out, for withdrawals only.
- **Planner → Apartment**: mortgage tracks (prime, CPI-linked, fixed), on the historical rate and CPI paths.
- **CI**: the quality gates on ubuntu and Windows (PowerShell 5.1 for the `.ps1` scripts); E2E on ubuntu only.
- **`data\app.db`**: every layout, watchlist, drawing, alert, strategy, leaderboard run, synthetic symbol, Planner
  scenario, agent, account and journal. Not in git, no backup; `update.ps1` leaves it alone.

## Rounds

| Round | What | Size | Needs | Recommended model (effort) | Economical model (effort) | What the economical one risks |
|---|---|---|---|---|---|---|
| M0 ✅ | **Backup and restore** of `app.db`: a consistent copy while the app runs, kept N days, checked, and a restore that never overwrites without a copy | S | — | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | A copy taken mid-write (WAL); a restore over a running backend |
| M1 ✅ | **E2E on Windows in CI**: the Playwright job on `windows-latest` too, with the paths, the ports and the scripts it brings out | S–M | — | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | A flaky job hidden with retries instead of fixed |
| M2 ✅ | **Rates and inflation in Markets**: each Israeli series with its history on a chart, the real rate, the monthly CPI print | M | — | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | A real rate computed with the wrong month's CPI (lookahead) |
| M3 ✅ | **A rate and inflation scenario in the Planner**: paths other than history, applied to every place the Planner uses the CPI or the rate | M–L | M2 | Opus 5.5 (high) | Sonnet 5.5 (high) | A path applied in one place and not in another (mortgage vs tax indexation) |
| M4 ✅ | **Tax across the years** for a market account: each year's realized gains and losses, losses set off and carried forward, dividends, the foreign tax withheld | L | — | Opus 5.5 (xhigh) | Opus 5.5 (high) | A wrong order of set-off; a real gain indexed from the wrong day; a rule stated without its source |
| M5 ✅ | **The savings vehicles compared**: a plain account, a study fund (keren hishtalmut) and an investment provident fund (kupat gemel lehashkaa), same deposits, same market | L | M4 | Opus 5.5 (high) | Sonnet 5.5 (high) | Stale ceilings; a vehicle's rule simplified without saying so |
| M6 ✅ | **Retirement in two phases**: deposits for N years, then withdrawals by a rule, in one run; the chance the money runs out, by vehicle; months beyond the data drawn and reported as assumptions | L | M4, M5 | Opus 5.5 (high; xhigh if lots are carried in every realization) | Sonnet 5.5 (high) | Tax counted twice at the switch; the withdrawal maths re-derived instead of reused; drawn months reported as if they were history |
| M7 ✅ | **Learn pages, the guide and the close** | S–M | all | Sonnet 5.5 (medium) | Haiku 5.5 (high) | A stale number in the text |
| M8 ✅ | **The review's decisions** (ADR 0102): the rules as the user chose them, the real rate by Fisher, long runs with progress and Cancel | M | M7 | Opus 5.5 (high) | Sonnet 5.5 (high) | A rule changed without its learn page; a percent that stalls |

Order: M0 first (cheap, and it protects the live accounts' journals); M1 next (it guards every later round on the
user's platform). M2 → M3 and M4 → M5 → M6 are two chains that can run in either order; M7 last.

## The rounds

### M0 — Backup and restore (done, 2026-12-03, ADR 0091)

The user's answers (2026-12-03): the backend backs up once a day; tiers of 7 days, 4 weeks and 12 months; a second
folder from `.env` (`BACKUP_DIR`); `bars.db` too, weekly, 2 kept; a line in Settings with a warning; a restore
script with a numbered list and a confirmation.

- `app/storage/backup.py`: SQLite's online backup into a part file, made one file (`journal_mode=DELETE`), checked
  (`integrity_check`), renamed `<kind>-YYYYMMDDTHHMMSSZ.db`; tiers kept, pruned only after a checked copy; the copy
  to `BACKUP_DIR`; a thread that looks a minute after the start and hourly, due read from the files; a CLI
  (`now`, `list`, `restore`).
- `GET` / `POST /api/backups`; Settings › Data (the newest of each, the folders, the warning, Back up now); a toast
  when the app opens if the last backup failed or is two days old (none before the first).
- `scripts/backup` and `scripts/restore` (`.ps1` + `.sh`): the restore refuses while ChartLab is open, stops the
  hidden backend, moves the current file and its `-wal` / `-shm` aside and puts them back on a failure.
- Tests: a backup mid-transaction, a corrupt copy refused, a killed copy never a backup, the tiers, due from the
  files, the second folder's failure apart, the warning, restore keeps and puts back; the API, the tab, the toast,
  an E2E of Back up now; CI runs both scripts under PowerShell 5.1.

### M1 — E2E on Windows in CI (done, 2026-12-03, ADR 0091)

The user's answers (2026-12-03): a subset on every push and every spec nightly; a Windows failure blocks.

- The E2E job is a matrix of ubuntu and Windows. On a push Windows runs smoke, shell, workspace, drawings,
  backfill, strategy and planner; nightly (01:17 UTC) and by hand (Actions › CI › Run workflow) every spec, on
  Windows only. The concurrency group includes the event, so a push does not cancel the nightly.
- The first full Windows run, and what it found, are in HANDOFF.

### M2 — Rates and inflation in Markets (done, 2026-12-03, ADR 0093)

- Markets → Israel gets a history: each series (the Bank of Israel rate, the CPI's change over 12 months, the
  monthly CPI change, USD/ILS, the new mortgages' rates) on a small chart, with a range.
- **The real rate**: the Bank of Israel rate minus the CPI's change over the 12 months known on that day (the CPI is
  published about the 15th of the next month: the value at day t uses only the prints published by t).
- Optionally, the macro series as chart symbols (e.g. `MACRO:CPI`), so that the chart, its indicators and the rule
  editor can read them. To decide in the round (it touches the data layer: ADR).
- A new series (if any, e.g. the market's expected inflation) only after its Bank of Israel series code is checked
  against the API, with a snapshot committed.

### M3 — A rate and inflation scenario in the Planner (done, 2026-12-03, ADR 0093)

- A scenario besides history: a path for the Bank of Israel rate and for inflation, set by steps ("+2 points for 3
  years, then back") or taken from a historical period moved to the plan's start.
- Applied everywhere the Planner reads them: the prime and CPI-linked mortgage tracks, CPI-indexed deposits and
  withdrawals, the real-gain tax's indexation, the real value of the results. A test that every reader takes the
  scenario's path, not history's.
- Compare shows history against the scenario side by side.

**The user's answers before M2 and M3 (2026-12-03).** M2: small charts only; the real rate is the BoI rate minus
the inflation over 12 months of the CPI known that day, a plain difference; a month's CPI is known from the 16th of
the next; only the existing series. M3: both forms (steps, a period moved); kept in the form, with Compare showing
the plan without it too; it applies from the plan's first day on, the past stays on history; it replaces both the
index chosen and the apartments' rates; a period keeps its rate levels as they were; a step is a level from month
N; windows and worlds take it as one fixed path; the entered quotes follow it in every run; a period too short for
the plan is refused with a message.

### M4 — Tax across the years (done, 2026-12-04, ADR 0096)

- A market account (Planner → Market) taxed **as it goes**, not once at the end: each sale (a fee's sale, a
  rebalance, a withdrawal) realizes its gain; each tax year sets losses against gains of the same year, carries the
  rest forward, and pays.
- Dividends taxed when paid; for a foreign asset, the tax withheld abroad and its credit, as the rules allow.
- The real gain: the cost indexed by the CPI from the buy to the sale, with the inflationary part exempt (and the
  rule for a real loss).
- Every rule with its source in a docstring and in the learn page, read on a stated date; where the model
  simplifies (e.g. no offset against other income), it says so on screen.
- Tests: hand cases from the sources' own examples where they have them; a property that taxing as you go never pays
  less than zero in total and equals the once-at-the-end tax when nothing is sold before the end and no loss arises.

### M5 — The savings vehicles compared (done, 2026-12-04, ADR 0096)

- Three vehicles on the same deposits and the same market path:
  - a plain account (M4's tax);
  - a study fund: the deposit ceiling for the tax exemption, the six-year liquidity date, gains exempt within the
    ceiling, the management fees' typical range;
  - an investment provident fund: the yearly deposit ceiling, a lump sum taxed on the real gain, or from age 60 as an
    annuity, the rules of that route.
- The ceilings and rates as a dated table with sources (as `tax_presets.py`), editable on screen.
- The result: each vehicle's net value at the chosen date and its yearly return, and where the difference comes from
  (tax, fees, ceiling).
- Out of scope: pension funds (an annuity's actuarial factors), employer deposits' income tax, a specific fund's
  track record.

**The user's answers before M4 and M5 (2026-12-03).** M4: the tax timing a choice, at the end by default; a year's
tax paid once, on its last month end; a yearly rebalance optional; a "By the law" cost index added; section
92(a)(4) (a loss against the same year's dividends) modelled; the foreign tax now, 0 % by default; the capital-gains
rate editable; reach: Market, Compare and the Withdraw handover; a checkbox "Count a loss as a tax shield" (the
simple version, said on screen not to be the law). M5: the three vehicles only; a section in the Market tab; an
employee's study fund; today's ceilings moved by the CPI; a provident fund as a lump sum with an annuity line; the
published average fees (0.55 % and 0.64 %); above a study fund's ceiling the nominal gain (unverified); the
provident fund's ceiling 83,641 (unverified, an official 2026 document says 81,711); the statute cited from the
official PDFs. Without a new choice no number changes.

### M6 — Retirement in two phases (done, 2026-12-04, ADR 0099)

- One plan: deposits for N years (Market's deposits, in one vehicle or several), then withdrawals by a rule
  (Withdraw's fixed or percent rule) from what was built.
- Many realizations (history, reversed months, synthetic, as Withdraw does): the chance the money lasts to a chosen
  age, the income fan, the sustainable amount; for each vehicle from M5.
- Reuses `app.planner.withdraw` and `withdraw_study` for the second phase; the switch hands over the lots with their
  cost, so no gain is taxed twice. A test checks a plan with zero years of deposits equals Withdraw's run.
- **Both phases in every realization.** Today Withdraw's Study and Simulate, from a Market plan, take what the plan
  accumulated as one capital at its cost share (`api/withdraw_study.py`): only the withdrawal years vary, and a crash
  just before the switch is never drawn. M6 runs the deposit years and the withdrawal years on the same path in each
  realization.
- **Withdrawals from the vehicles** (M5 stops at the end of the deposits): a study fund's exempt part after its lock,
  a provident fund's lump-sum withdrawals on the real gain, and its annuity route from 60. Each rule with its source
  and date (`vehicles.FACTS`), the unconfirmed ones marked; what is simplified (an annuity's actuarial factor) said on
  screen.

#### When history is shorter than the plan (added 2026-12-04, the user's request)

A 40-year plan (20 years of deposits, 20 of withdrawals) on an asset with 20 years of data has no historical window
at all, and a block bootstrap of 20 years strings the same 240 months into every world (`effective` = 0.5). M6 keeps
these plans usable and says, in data and on screen, which months are history and which are assumptions.

- **Data depth today.** The historical CPI is used from 1994 on (`inflation.HISTORICAL_FROM`: the hyperinflation is
  excluded), so a plan on the historical CPI resamples at most about 33 years. An assumed CPI leaves USD/ILS, which
  reaches 1954 but holds the pegged years and the devaluations of the 1980s. A long index without them is `^GSPC`
  (Yahoo, from 1927) with "Convert dollar assets by the USD/ILS rate" off and an assumed CPI. A bootstrap panel is
  the months every series covers (`scenario_data.panel_of`): one short asset shortens the whole mix.
- **x, the first drawn month, by run kind.** A plan that starts today: every month is drawn; what can be reported is
  the history the draws come from and `effective`. A plan that started in the past: history up to the last bar,
  drawn after it (a single run beyond its data is refused today: "has no data after …: end the plan by then"; the
  splice is a new engine step). Study: each start has its own x; windows with different real shares are not pooled
  into one probability without saying so.
- **Estimating the drawn months (options).**
  0. Already there: a synthetic symbol (Phase K, K2's five families, any length, μ and σ the user's) as a Planner
     asset; its whole path is an assumption.
  1. **History, then drawn** (recommended): an asset is history to its last bar, then continued by a block bootstrap
     of its own history, or by a model with μ and σ estimated from it or set by the user. It lets Study run long
     plans.
  2. **The uncertainty of the mean** (recommended as a choice, off by default): each world shifts the mix's mean log
     growth by a draw from $N(0, \Sigma/T)$, jointly for the mix (so the correlations hold), on its own random
     stream (so with it off the worlds are exactly today's; `paths.py` promises a plan change does not change the
     worlds). Whether the CPI and USD/ILS shift too is a choice.
  3. **Sensitivity** (recommended): the same plan with the future 1 and 2 points a year worse than the past, as a
     small table of the chance the money lasts.
  4. **A longer proxy** (beta backfill to a long index): the asset's history extended back by its beta; α = 0 is an
     assumption, not caution. It touches the data layer: a round of its own, not M6.
- **Reporting.** In the API, not only in text: the first drawn month, the months from history and the months drawn,
  the method, the history range drawn from, `effective`, and a `source` per row (`history` or `drawn`) that reaches
  the CSV and the charts. On screen (English, verbatim as proposed):
  - a plan that started in the past: "From 12/2026 on, the market is drawn from 01/2006–11/2026 by block bootstrap,
    not history: these months are assumptions only.";
  - a plan that starts today: "Every month of this plan is drawn: the draws reuse 20 years of history
    (01/2006–11/2026) for a 40-year plan.";
  - charts: a vertical line at x labelled "Drawn from here: assumptions only", the drawn part lighter;
  - Study: "N of M starts run past 11/2026; their later months are drawn.", with the chance over the history-only
    starts beside it when there are any.
  No grade and no wording that reads as advice; a warning threshold, if any, is a number the user sets. The defaults
  change no existing number: the report appears only when some month is drawn.

**The user's answers before M6 (2026-12-04)** (questions 7 to 26, asked in Hebrew). A choice in Withdraw under From a
Market plan, not a new tab; the plan's ages from the birth date (day, month and year); each vehicle alone, side by
side; the fixed and percent rules only; the exact lots in every realization; a provident fund's withdrawals untaxed
from 60 with no actuarial factor (before 60, the lump sum's tax), said on screen; a study fund withdrawn before its
lock taxed at a rate the user enters on the whole amount withdrawn (47 % by default, the user's number); inside a
vehicle each part pays pro rata to its value; money on the first day only as the plain account's capital and cost
share; the drawn months by a block bootstrap, a model with μ and σ estimated from history, or the user's μ and σ (not
K2's families), from the panel of months every series covers; Study's starts extended by drawing, with the report; a
single run past the last bar still refused; the uncertainty of the mean a choice, off by default, the market only; no
sensitivity table; 500 worlds by default; a run is slow above 10 s; no warning threshold on the share drawn; a study fund's part above its ceiling taxed on its nominal gain, as M5, with a note on
the source that reads it as real; the vehicles' sustainable amounts on a separate button if a run is slow with them.

### M7 — Learn pages, the guide and the close (done, 2026-12-04)

- Learn pages: the real rate and lookahead in macro data; taxing as you go and loss carry-forward; the study fund and
  the investment provident fund, with their sources; sequence risk and the chance of running out; drawn months,
  `effective` and why a short history is little information.
- The user guide: Markets (Israel), Planner (the scenario, the tax, the vehicles, the two-phase plan), Troubleshooting
  (backup and restore), each control in `controls.json` (CLAUDE.md §9; most of it done in each round).
- The phase's review, the docs, ROADMAP and README.

## Questions for the user before the rounds

| # | Question | Round |
|---|---|---|
| 1 | ~~How many backups to keep, and a second folder off the disk?~~ Tiers 7+4+12, `BACKUP_DIR` (2026-12-03) | M0 |
| 2 | ~~E2E on Windows on every push, or a subset and the whole suite nightly?~~ A subset, nightly whole (2026-12-03) | M1 |
| 3 | ~~The macro series as chart symbols too, or only Markets' small charts?~~ Small charts only (2026-12-03) | M2 |
| 4 | ~~The scenario as steps, as a historical period moved, or both?~~ Both (2026-12-03) | M3 |
| 5 | ~~Foreign withholding tax and its credit: in M4, or later?~~ In M4, 0 % by default (2026-12-03) | M4 |
| 6 | ~~Vehicles: the three above only, or also a pension fund's savings part (no annuity)?~~ The three (2026-12-03) | M5 |
| 7 | ~~The retirement plan by age (birth date) or by years from today?~~ By the birth date, day, month and year (2026-12-04) | M6 |
| 8 | ~~How are the drawn months estimated: a bootstrap of the asset's own history, a model with μ and σ from it, the user's μ and σ, or K2's families too?~~ A block bootstrap, a model with μ and σ estimated from history, or the user's μ and σ; not K2's families (2026-12-04) | M6 |
| 9 | ~~Study: extend each start past the data by drawing, or keep it history only?~~ Extended by drawing, with the report and the chance over the history-only starts beside it (2026-12-04) | M6 |
| 10 | ~~The uncertainty of the mean: offer it as a choice (off by default)? Do the CPI and USD/ILS shift with it?~~ A choice, off by default; the market only, the CPI and USD/ILS do not shift (2026-12-04) | M6 |
| 11 | ~~The sensitivity table: which shifts (e.g. −1 and −2 points a year)?~~ No sensitivity table in M6 (2026-12-04) | M6 |
| 12 | ~~The switch: the exact lots in every realization (slower), or one capital at its cost share (today's Study)?~~ The exact lots in every realization (2026-12-04) | M6 |
| 13 | ~~Withdrawals from the vehicles: the annuity as withdrawals untaxed from 60 (no actuarial factor), said on screen?~~ Yes: untaxed from 60, no actuarial factor; before 60 the lump sum's tax; said on screen (2026-12-04) | M6 |
| 14 | ~~The vehicles side by side, each alone (as M5), or a mix with an order of withdrawal?~~ Each alone, side by side (2026-12-04) | M6 |
| 15 | ~~Where: a new Retirement tab, or a choice in Withdraw?~~ A choice in Withdraw, under From a Market plan (2026-12-04) | M6 |
| 16 | ~~Withdrawal rules: fixed and percent only, or also guardrails?~~ Fixed and percent only (2026-12-04) | M6 |
| 17 | ~~Inside a vehicle, which part pays a withdrawal first (a study fund's part within its ceiling or above it; a provident fund or the account its excess went to)?~~ Each part pro rata to its value (2026-12-04) | M6 |
| 18 | ~~A study fund's withdrawal before its lock?~~ Taxed at a rate the user enters, on the whole amount withdrawn; 47 % by default (the user's number) (2026-12-04) | M6 |
| 19 | ~~Money in the plan on its first day?~~ A capital and its cost share in the plain account only; the funds start empty (2026-12-04) | M6 |
| 20 | ~~The drawn months: from the months every series covers (the panel), or each series from its own history?~~ The panel, jointly (2026-12-04) | M6 |
| 21 | ~~A single run (Run) past the last bar?~~ Still refused, its message pointing to Simulate and Study (2026-12-04) | M6 |
| 22 | ~~The two-phase Simulate's default number of worlds?~~ 500 (2026-12-04) | M6 |
| 23 | ~~When is a run slow?~~ Above 10 s: the screen says so, with the time measured and what multiplied it (2026-12-04) | M6 |
| 24 | ~~A warning threshold on the share of months drawn?~~ None: the report only (2026-12-04) | M6 |
| 25 | ~~A study fund's part above its ceiling: tax the nominal gain (M5) or the real gain (an MoF chief economist's footnote, October 2025, reads the exemption as 25 % of the real gains)?~~ Nominal, as M5, with a note on that source; unverified (2026-12-04) | M6 |
| 26 | ~~The vehicles' sustainable amount, if a two-phase run is too slow with it?~~ On a separate button for the vehicles; the account's in every run (2026-12-04) | M6 |

## Risks

- **Tax rules change and have conditions.** Each rule is dated and sourced; a condition left out is said on screen.
  A change of a number needs the user's decision and an ADR (HANDOFF rule).
- **Lookahead in macro data.** The CPI arrives about two weeks after its month; every reader uses the print known on
  the day.
- **Windows CI minutes.** The E2E suite is about 25 minutes on ubuntu and may double on Windows (question 2).
- **Backups are only as good as a restore.** M0 tests a restore, not only a copy.
- **Long plans on short histories.** A probability over drawn months is an assumption; M6 reports the first drawn
  month, the share drawn and `effective` with every result, and never pools windows of different real shares silently.
- **Speed.** The tax by year is about twice as slow; both phases in every realization, for each vehicle, multiply it.
  M6 measures it and says so on screen when a run is slow.
