# Phase DT — Ideas from the Day Trader skill pack (plan)

- Status: **done** 2026-12-10 (DT16, ADR 0140: the review in [DT_REVIEW.md](DT_REVIEW.md)); planned 2026-12-05; DT1 done 2026-12-06 (ADR 0122), after DEF0; DT2 and DT3 done 2026-12-06 (ADR 0124); DT4 and DT5 done 2026-12-06 (ADR 0126); DT6 and DT7 done 2026-12-06 (ADR 0127); DT8 done 2026-12-06 (ADR 0128); DT11 to DT14 done (ADR 0130, 0132, 0133, 0135); DT15 done 2026-12-10 (ADR 0136). Asked for by the user on 2026-12-05: read the Day Trader skill pack
  as inspiration for ChartLab, "mainly for everything about predicting buys and sells and computing optimal
  positions"; then "don't run it: research, build a work plan, call it Phase DT and split into rounds everything that
  can be built into my interface".
- Source: `github.com/jakeschincariol/day-trader-skill`, commit `3d0f4ef` (2026-10-20), MIT licence, read on
  2026-12-05 (all eleven `SKILL.md` files and the README). Eleven Claude skills, plain Python over free Yahoo,
  Nasdaq Trader, SEC EDGAR and House Clerk data: scanner, news, entry, exit, timemachine, budget, risk, broker,
  alerts, analyst, pelosi. No code was copied; a round that copies any keeps the MIT notice in `NOTICE`.
- Order: after Phase DEF (the standing order, 2026-12-04: ES, then DEF), unless the user decides otherwise.
  Changed 2026-12-06: DT may start once DEF0 (the Settings frame) is in, beside the other DEF rounds.

## The user's answers (2026-12-05, while planning)
| # | Question | Answer |
|---|---|---|
| 1 | When | Plan only for now; nothing is built in this session |
| 2 | Which rounds | All of them: the setup's history, the session clock, exits and sizing, the check and the scanner, and everything else that fits the app |
| 3 | Horizon | Intraday and daily alike: every tool works on both; flat-by applies to intraday only |
| 4 | The pool's depth | Both side by side: all the history and a recent window (60 days by default, a setting) |
| 5 | Skills | Add a round of Claude skills over ChartLab, like the pack's, for the useful workflows (DT15); every round is a future task |
| 6 | Ideas beyond the pack | All ten (better prediction, explanations, confidence and sizing) as future tasks |
| 7 | Where they go | Inside DT: into DT1, DT3, DT4 and DT5, and three new rounds (DT11 to DT13) |
| 8 | Two gaps | Costs in the setup's history (gross and net R, DT1) and survivorship bias stated as a limit (DT1, DT6) |

## Rules for every round
- **Settings go to DEF's frame** (the user's decision, 2026-12-06): every default a round adds (limits, windows,
  fractions, thresholds) is a field of section 18, "Day trading", of `AppSettings` (`docs/DEF_PLAN.md`), with its
  guide line, not a constant or a local store of its own.
- **Paper only (CLAUDE.md §10).** The pack's `trader-broker` sends orders to Alpaca or IBKR: that part is **out of
  scope**. Nothing here calls a trading, account or order endpoint; a "ticket" goes at most to ChartLab's own paper
  accounts (ADR 0090), if the user says so (question 12).
- **Data through `BarService`.** The pack reads Yahoo's 60 days of 5-minute bars; ChartLab has Alpaca's 5-minute
  bars back to 2016 (`scripts/backfill`). A new source (SEC EDGAR, the House Clerk) is a provider under
  `app/data/providers`, with fixtures, rate limits and `OFFLINE=1`, and only with the user's approval (question 9).
- **Never** change indicator ids, params, defaults, numeric results or the golden models. A new number is a new
  output with its own harness (golden model, hand vectors, properties with `check_no_lookahead`).
- **Deterministic by default.** The Trade plan uses every historical window once, with no random draws (ADR 0012).
  Random replays only if the user asks (question 8), then with a recorded seed shown beside the result.
- **The pack's honest wording, kept:** "matched a rule", never "a buy"; a partial scan says how partial; a hit
  older than a bar says so; a stop is "a plan, not a guarantee" (a gap fills past it); a replay "is not a
  prediction"; every quote shows its age.
- Every displayed number through `format(value, kind)` (ADR 0105); the guide follows the UI (ADR 0087).

## What ChartLab already has (the pack, mapped)
| The pack | What it does | ChartLab today | Gap (a round below) |
|---|---|---|---|
| `trader-timemachine` | 10,000 resampled rests-of-session from the same time of day over 60 days; the same rule re-run on each past session; a verdict against break-even | **Trade plan** (T1, ADR 0012): every past path at today's volatility, the Brownian bridge for a bar that touches both levels, P(target / stop / neither), E[R], Kelly $f^*$, an EV heat map, walk-forward calibration | No **history of the setup itself** (DT1); paths not tied to the **time of day** and not ending at a **flat-by** time (DT2); no break-even verdict (DT1) |
| `trader-exit` | Stop at the opening range's mid or low, %, K×ATR, a price; target as R; stop rounded away from the entry; refused when too tight for the spread; flat by 15:55 | The engine's stops and targets (B1, B3): ATR stops, trailing, scale-out, break-even | Those stop rules in the Trade plan drawing, and a **spread floor** from A2b's spread by time of day (`app.data.spread_profile`) rather than the pack's fixed 0.05 % (DT3) |
| `trader-budget` | Whole shares = the smallest of four limits; says **which limit decided**; re-sizes at a fresher, higher price and refuses when reward:risk fell; a weights mode splitting a budget with a cap and redistribution | Sizing in the strategy (B3), the ticket's size (AG1b, ADR 0089), portfolio weights (AG4, ADR 0094) | The **binding limit named**; the **re-size at a fresh price** and its refusal; a budget split for a list (DT4) |
| `trader-risk` | PASS / BLOCK per order with the reasons: max loss, reward:risk, the day's risk as the sum of max losses at the stops, trades a day, the entry window (09:45–15:30, early closes), duplicates, an optional PDT guard; an exit never blocked; a batch checked as if each order filled; a price over 15 minutes old not used | AG4 limits (exposure, per symbol, positions, a daily loss stop, a drawdown kill switch) gating the agents' entries | A **pre-trade check of one ticket** on screen; the **day's risk budget at the stops**; the **entry window**; the stale-price rule (DT5) |
| `trader-entry` | The first **closed** bar above the opening-range high (or a level), with an optional volume multiple of the range bars; waiting / triggered / expired / not open yet | The `opening_range` indicator, indicator alerts (G8, ADR 0082), the screener on the last closed bar (B5, ADR 0048) | An **ORB trigger** state per symbol, with the volume check and the entry window (DT6) |
| `trader-scanner` | A universe built from Nasdaq Trader's lists (common stock, ADRs; no warrants, units, preferreds); a daily scan on closes (20-day closing high, bull flag, reclaim of the 20-day mean, RSI(14) under 30, oversold bounce); an intraday ORB scan in two stages | The universe (`config/universe.toml`), sectors and breadth (Phase E), the screener over a watchlist's strategies (B5) | The five daily rules as built-in strategies, the **intraday ORB scan** of the universe and the two-stage trick (DT6) |
| `trader-alerts` | From a plan, three alerts in one go (stop, target, "flat by" at the flat-by time); above / below, % move from the previous close, a time of day, the opening bell; each rings once, re-arms on request, carries a date; a time alert moves with an early close | Price and indicator alerts (G8), checked on the server while the app runs | **Alerts from a plan**, **time** and **% move** rules, the opening bell, date-scoped rules, the early-close shift (DT7) |
| `trader-news` | Headlines and 8-K filings per ticker, only what is new, each tagged (earnings, analyst, legal, deal, capital, people, risk, halt, regulatory, macro), important 8-K items flagged, a MOVING mark at 3 % from yesterday's close | Alpaca news by bar with a study around unusual news days (E9, ADR 0080), halts (E8) | **Tags** and **"new since you looked"**, the move beside the headline, an **earnings date inside the trade** warning; 8-K filings only with a new source (DT8) |
| `trader-analyst` | Quarterly revenue, margins, net income and EPS from SEC XBRL company facts, each against the same quarter a year before, TTM, a derived Q4, a one-off flag | None: no fundamentals | A new source, SEC EDGAR (DT9, optional) |
| `trader-pelosi` | Congress members' disclosed trades from the House Clerk's PDFs, the days to disclose, trades in held stocks flagged | None | A new source and PDF parsing (DT10, optional) |
| `trader-broker` | Renders the ticket, records the user's yes, sends the order to Alpaca or IBKR | Recommendation tickets (AG1b) and paper accounts inside ChartLab (AG2, ADR 0090) | **Out of scope** for a real broker; a one-trade path to ChartLab's own paper account (DT14) |

## Ideas beyond the pack (the user's choice, 2026-12-05)
Ten ideas, none of them in ChartLab today (checked against F1, B4, AG5, AG6, AG7 and G1), all taken into DT as future
tasks (answers 6 and 7):

| # | Idea | Goes to |
|---|---|---|
| a | One calibrated probability that combines the forecast's P(up), AG6's filter, the regime and the setup's history | DT11 |
| b | Conformal prediction: a range for the move with a coverage guarantee and no assumed distribution | DT11 |
| c | The setup's history split by regime (G1) and by the volatility's percentile | DT1 |
| d | MAE and MFE: how far each firing went against and for the trade, and stops and targets read from them | DT1 (measured), DT3 (used) |
| e | The "why" card: the decision's formula with the bar's own numbers in it, each term's share | DT12 |
| f | What would change the decision: the nearest price or input that crosses the threshold | DT12 |
| g | A decision journal: each decision with its inputs, its outcome later, and a calibration of the user's own confidence | DT13 |
| h | Kelly from the lower bound of the edge's confidence interval, not its point estimate | DT4 |
| i | An evidence ladder (thin, moderate, strong) from n, the interval, the two windows' agreement and PBO, each with a size cap | DT4 (the ladder), DT5 (enforced) |
| j | Correlated positions counted as one bet in the day's risk | DT5 |

These make the evidence and the sizing stricter; none of them promises a profit. A bigger position follows only
from stronger evidence, by rules set in advance.

## Rounds at a glance
Every round is a **future task**: nothing is built yet. "Session" groups the rounds that can share one session (the
user decides; CLAUDE.md §9 allows several rounds in one session when the user says so); a session runs at the
highest model and effort among its rounds.

| Round | What | Status | Model | Session |
|---|---|---|---|---|
| DT1 | The setup's own history, by regime and volatility, with MAE/MFE and the verdict against break-even | Done (ADR 0122) | Opus 5.5, high | S1, alone (the largest; DT2 to DT5, DT11 and DT15 build on it) |
| DT2 | The session clock: paths from the same time of day, ending at flat-by | Done (ADR 0124) | Opus 5.5, high | S2, with DT3 (both inside the Trade plan) |
| DT3 | Exit rules in the Trade plan drawing, stops and targets from MAE/MFE, the spread floor | Done (ADR 0124) | Sonnet 5.5, high | S2, with DT2 |
| DT4 | Sizing: the binding limit, the fresh-price re-size, Kelly from the lower bound, the evidence ladder, the budget split | Done (ADR 0126) | Opus 5.5, high | S3, with DT5 (the same limits) |
| DT5 | The pre-trade check: PASS or BLOCK, the day's risk at the stops, correlated positions, the ladder's caps | Done (ADR 0126) | Opus 5.5, high | S3, with DT4 |
| DT6 | Setups: the five daily rules as strategies, the ORB scan and trigger | Done (ADR 0127) | Sonnet 5.5, high | S4, with DT7 (the trigger becomes an alert) |
| DT7 | Alerts from the plan and the clock | Done (ADR 0127) | Sonnet 5.5, high | S4, with DT6 |
| DT8 | News before the trade: tags, new since you looked, earnings inside the trade | Done (ADR 0128) | Sonnet 5.5, high | S5, alone (question 9: later, no SEC) |
| DT9 | Optional: earnings from SEC filings (a new source) | Moved to QB7 (2026-12-11, the user's decision): QB7's point-in-time fundamentals store from SEC EDGAR carries DT9's report; QB7 deferred (2026-12-12) | Opus 5.5, high | In Phase QB |
| DT10 | Optional: Congress's disclosed trades (a new source) | Dropped (2026-12-11, the user's decision): disclosed weeks late, no use for a day trade, a PDF dependency | Sonnet 5.5, high | — |
| DT11 | One calibrated probability and conformal ranges | Done (ADR 0130) | Opus 5.5, high | S6, alone (walk-forward with purging, the heaviest statistics) |
| DT12 | The "why" card and what would change the decision | Done (2026-12-07, ADR 0132) | Opus 5.5, high | S7 (DT13 out, answer 11) |
| DT13 | The decision journal and the calibration of the user's own confidence | Done (2026-12-07, ADR 0133) | Sonnet 5.5, high | S7 (`/chartlab-journal` in DT15b) |
| DT14 | The day-trade desk: one screen through the steps | Done (2026-12-10, ADR 0135) | Opus 5.5, high | S8, alone (it needs DT1 to DT13) |
| DT15 | Claude skills over ChartLab, like the pack's | Done (2026-12-10, ADR 0136) | Sonnet 5.5, high | DT15a and DT15b together, after DT14 (DT9 and DT10's skills out) |
| DT16 | The close: learn pages, the guide, a review, one combined demo | Done (2026-12-10, ADR 0140) | Sonnet 5.5, medium | S9, with DT15b |
| DT17 | The open items of DT16's review | Done (2026-12-11, ADR 0144) | Opus 5.5, high | Alone, after DT16 |

At most nine sessions for DT1 to DT16 (DT10 and DT15a apart), fewer if the user merges more.

## Rounds
Each round lists what it builds, where, and the recommended model. Every round ends with the cleanup pipeline,
the area's tests, the guide and a demo line in `HANDOFF.md`.

- **DT1 — The setup's own history and the verdict.** *Opus 5.5, high.*
  - An event study (`app/analysis/setup_history.py`): every past bar where a setup fired, each run with the plan's
    stop and target rules to target, stop or neither (out at the flat-by time intraday, at h bars on daily bars),
    and its R. Setups: an ORB, a close above a level, the scanner's five daily rules (DT6), or a strategy's entry
    (`strategies/`).
  - Beside the Trade plan's unconditional odds (the lift: does the setup add anything over any bar?): n fired,
    target / stop / neither, the mean R, and the same over the recent window (answer 4).
  - Split by the regime (G1) and by the volatility's percentile (idea c), each cell with its own n.
  - Each firing's MAE and MFE in R (idea d), and their distributions.
  - **Costs (answer 8):** each firing's R gross and net of the engine's cost model (B3: commission, slippage) and
    the spread at that time of day (A2b), side by side; the verdict and the lift on the net R. A setup whose edge
    is smaller than its costs says so.
  - **Survivorship bias (answer 8), stated on the screen:** the universe holds today's listed symbols only; stocks
    delisted or bankrupt since are missing, so a buy-the-dip setup looks better than it was. No fix without a source
    of delisted symbols; the limit is written beside every result and on the learn page.
  - The verdict line against break-even, $p^* = 1/(1+R)$, on the firings that hit one side (thresholds: question 7),
    and a line when more than 40 % hit neither.
  - Overlapping firings: a new one counts only once the previous one is closed (one ORB a day); asked at the round's
    start. The number of setups and parameters tried on the symbol is shown, with B4's corrections.
  - A bar that touches both levels counts as the stop, as in the pack, or is split by the Trade plan's bridge
    (question 13).
- **DT2 — The session clock.** *Opus 5.5, high.*
  - For intraday bars, the Trade plan's paths taken from the same time of day (± k bars) and ending at a flat-by
    time: the session's close, an early close from the exchange calendar, or the user's time.
  - "Still open at flat-by" and the fan of the price there (median, 5–95 %). All history and the recent window side
    by side.
  - Random replays with a seed only if the user asks (question 8).
- **DT3 — Exit rules in the Trade plan drawing.** *Sonnet 5.5, high.*
  - Stops at the opening range's mid or low, a %, K×ATR on the session's bars, or a price; the target as a multiple
    of R or a price; the stop rounded away from the entry to the symbol's tick, the target to the nearest tick.
  - Stops and targets read from DT1's MAE and MFE (idea d): a stop beyond the MAE that most winners never reached, a
    target at a chosen percentile of the MFE, each with its percentile shown.
  - Refused, with the reason and the fix: a stop on the wrong side, a target already passed, a stop inside the
    spread at that time of day (A2b), an entry after the flat-by time.
- **DT4 — Sizing.** *Opus 5.5, high.*
  - Whole shares (fractions for crypto) = the smallest of: max loss at the stop ÷ risk per share, the position cap,
    the largest order, the cash after a buffer; the table of all four with the deciding one marked.
  - The entry it sizes at: the higher of the plan's and a fresh quote (under 15 minutes old); refused when reward:risk
    falls under the minimum ("the move already happened").
  - Kelly from the lower bound of the edge (idea h): $f = \max(0, f^*(\underline{p}))$, with $\underline{p}$ the
    lower bound of the hit rate's confidence interval, as a fraction the user sets (half Kelly by default, asked); a
    thin record gives a small size even when its mean looks good.
  - The evidence ladder (idea i): thin, moderate or strong, from n, the interval's width, the agreement of all
    history and the recent window, and PBO (B4); each level a size cap the user sets.
  - A budget split over a list by weights: the buffer off the top, weights renormalised, a cap with its excess
    shared out, slices under the minimum dropped (if AG4's weights do not already cover it; checked at the round's
    start).
  - In the Trade plan and on the agents' tickets.
- **DT5 — The pre-trade check.** *Opus 5.5, high.*
  - One ticket (or a list) checked on screen, PASS or BLOCK with every reason: max loss, reward:risk, the day's risk
    as the sum of max losses at the stops of today's entries, trades today, the entry window (default 09:45–15:30
    New York, shifted on an early close), duplicates, the price's age, the evidence ladder's cap (idea i).
  - Correlated positions (idea j): the day's risk counts open and new positions with their correlation, so two
    correlated stocks do not pass as two small bets.
  - A list checked in order as if each passed order had filled; an exit only warned, never blocked.
  - On AG4's limits and the paper accounts' log; paper only. An optional PDT guard (question 14).
- **DT6 — Setups: the opening-range scan and the daily rules.** *Sonnet 5.5, high.*
  - The five daily rules on closes as built-in strategies (one implementation for the screener, the backtester, the
    agent and DT1): 20-day closing high, bull flag (up > 10 % over 10 sessions, then 5 closes inside 5 %), a reclaim
    of the 20-day mean, RSI(14) under 30, an oversold bounce.
  - The intraday ORB scan of the universe or a watchlist in two stages (closes as a necessary condition, then highs
    and lows), each symbol's state (waiting and how far, triggered with the bar and the price, expired, not open
    yet), the optional volume multiple of the range bars, listed most traded first.
  - The scan states the survivorship limit (answer 8): today's listed symbols only.
- **DT7 — Alerts from the plan and the clock.** *Sonnet 5.5, high.*
  - "Alert my plan": the stop, the target and the flat-by time in one go, dated to the plan's day.
  - New rules: a time of day on trading days (moved on an early close), a % move from the previous close (up, down or
    either, at most once a day), the opening bell, re-arm when the price comes back.
  - An ORB trigger from DT6 as an alert.
- **DT8 — News before the trade.** *Sonnet 5.5, high.*
  - Alpaca's headlines tagged by keyword (earnings, analyst, legal, deal, capital, people, risk, halt, regulatory,
    macro), "new since you last looked", the move from yesterday's close beside each headline, a MOVING mark (3 %,
    a setting).
  - A warning when an earnings date falls inside a planned trade (the date's source: question 10).
  - 8-K filings with their important items only with the SEC source (question 9).
- **DT9 — Earnings from the filings (optional, a new source).** *Opus 5.5, high.*
  - SEC EDGAR's XBRL company facts: revenue, gross, operating and net margins, net income and diluted EPS by quarter,
    each against the same quarter a year before, TTM; Q4 derived from the 10-K and marked; a one-off flag when net
    income exceeds operating income; banks without a gross margin.
  - A provider with fixtures and the SEC's rate limit; SEC asks for a User-Agent with a name and an email (the
    user's own, kept in `.env`, never sent elsewhere).
- **DT10 — Congress's disclosed trades (optional, a new source).** *Sonnet 5.5, high.*
  - The House Clerk's yearly index and the PTR PDFs: who, owner, ticker, buy or sell, options, amount range, trade
    and filing dates, days to disclose (over 45 flagged); trades in held symbols flagged. Always says it is public,
    days or weeks late, not early. PDF text extraction is a new dependency (asked first).
- **DT11 — One calibrated probability and conformal ranges.** *Opus 5.5, high.*
  - Idea a: the forecast's P(up) (F1), AG6's meta-label, the regime (G1), the setup's history (DT1) and the session
    clock (DT2) combined by a stacked logistic model, walked forward with purging and an embargo like AG6, then
    calibrated (isotonic, or Platt with few points); its reliability diagram and Brier score against each input
    alone, and against a constant. A source that adds nothing gets no weight, and the screen says so.
  - Idea b: split conformal prediction for the move over h bars, on the walk-forward residuals: a range with a stated
    coverage (80 % and 90 %), its empirical coverage measured out of sample, and an adaptive version for a changing
    volatility.
  - A golden model and properties (no look-ahead, coverage at least the nominal level on exchangeable data).
- **DT12 — The "why" card and what would change it.** *Opus 5.5, high.*
  - Idea e: every recommendation, size and verdict shown as its formula with the bar's own numbers in it. For a
    logistic model each term $\beta_i x_i$ is exact and adds up to the log-odds, so the card lists the terms, their
    sum, the probability and the threshold; for sizing, each limit's arithmetic (DT4). It complements AG7's words with
    the arithmetic itself, and every number comes from the computation, never from Claude.
  - Idea f: the nearest change that would flip the decision: the close, the volatility or an input at which the
    probability crosses the threshold, or the stop at which the size changes, solved exactly where the model is
    monotone and by bisection otherwise.
- **DT13 — The decision journal.** *Sonnet 5.5, high.* Done (2026-12-07, ADR 0133): the user's own decisions only
  (answer 20), recorded in Size & check; the Journal tab.
  - Idea g: every decision, the user's or a model's, recorded with its inputs, its stated probability and the
    evidence level; the outcome joined when the trade closes (or the horizon passes), on the paper accounts' log and
    the Trade plan's saved plans.
  - The calibration of the user's own confidence: a reliability diagram of "how sure was I" against "how often was I
    right", next to the models'; a table of the decisions that broke the user's own rules.
- **DT14 — The day-trade desk.** *Opus 5.5, high.*
  - One screen that walks a trade in the pack's order, each step a part that already exists: scan (DT6) → news (DT8)
    → trigger (DT6) → exits (DT3) → the setup's history and the session replay (DT1, DT2) → the calibrated probability
    and its range (DT11) → size and its evidence level (DT4) → check (DT5) → the "why" card (DT12) → alerts (DT7) →
    the journal (DT13).
  - The end: the ticket to ChartLab's own paper account with an explicit confirm, or no hand-off at all
    (question 12). Never a broker.
  - **Done (2026-12-10, ADR 0135).** A sidebar tab, Desk: the eleven steps as an accordion, each the tab's own
    component; a step's state (done, waiting, missing, blocked, stale) from a pure function of facts, nothing
    stored; "Draw the plan" from DT3's endpoint; DT11's probability into DT5 as a warning only (`odds_p`); on the
    desk no decision without a History Run and no "entered" on a BLOCK (Settings › Day trading › Desk); no
    hand-off (answer 1).
- **DT15 — Claude skills over ChartLab.** *Sonnet 5.5, high.*
  - What the pack is, made for ChartLab: skills (`.claude/skills/<name>/SKILL.md`, in git, English, plus a small
    standard-library Python script each) that call the running app's own API (`http://127.0.0.1:8000/api`), so a
    skill answers with the same numbers as the screen: one implementation (CLAUDE.md §2). Each says when to use it,
    what it reads, its steps, its rules and what it never does, in the pack's honest wording.
  - **DT15a, over today's API** (no DT round needed first):
    - `/chartlab-plan SYMBOL` — the Trade plan's odds, E[R] and size for an entry, a stop and a target
      (`/api/trade-plan`).
    - `/chartlab-scan` — the screener over a watchlist's strategies (`/api/watchlist/screen`).
    - `/chartlab-brief` — a morning brief of the watchlists: the move from yesterday's close, the news, the halts and
      the regime (`/api/news`, `/api/halts`, `/api/regime`).
    - `/chartlab-backtest STRATEGY SYMBOL` — a backtest with the honest metrics and the multiple-testing note
      (`/api/backtest`, `/api/evaluate`).
    - `/chartlab-risk SYMBOL` — volatility, VaR and ES (`/api/volatility`, `/api/risk`).
    - `/chartlab-alerts` — list, add, pause or delete an alert (`/api/alerts`).
    - `/chartlab-agents` — the paper agents' boards and accounts, read only (`/api/recommendations`, `/api/accounts`).
    - `/chartlab-planner` — a Market or Withdraw plan and the Equity tab's plan in words (`/api/planner/*`).
  - **DT15b, over DT's tools:** `/chartlab-history` (DT1), `/chartlab-session` (DT2), `/chartlab-size` (DT4),
    `/chartlab-check` (DT5), `/chartlab-orb` (DT6), `/chartlab-alert-plan` (DT7), `/chartlab-news` (DT8),
    `/chartlab-odds` (DT11), `/chartlab-why` (DT12), `/chartlab-journal` (DT13), and `/chartlab-earnings` and
    `/chartlab-congress` if DT9 and DT10 are built.
  - **Rules:** a skill only reads the local API or writes through it (alerts, saved plans, the journal); it never
    calls a broker, never names an Alpaca host (`test_alpaca_safety.py` scans `.claude/skills`), never places an
    order, and never prints a number the API did not return. When the app is not running it says so in one line.
  - **Tests:** every skill's frontmatter (name, description, argument hint), every endpoint it names exists in the
    OpenAPI schema, and its script runs on a recorded response with no network.
  - Each skill's line in the user guide (a new chapter, "Claude skills"), and how to copy them to `~/.claude/skills`.
  - **Done (2026-12-10, ADR 0136).** All eighteen (DT15a's 8, DT15b's 10; no earnings or congress skill, since DT9
    and DT10 were not built; no desk skill). One shared standard-library helper with the declared endpoints, the
    write confirm (`--yes`) and a twin of `app.display.fmt`; writes only the alerts and the decision journal;
    `scripts/install-skills` copies them to `~/.claude/skills`. The plan's endpoint names against the schema are
    in "Answers (before DT15)".
- **DT16 — The close.** *Sonnet 5.5, medium.*
  - Learn pages (the setup's history and break-even, MAE and MFE, the session clock, sizing to a max loss, Kelly
    from the lower bound and the evidence ladder, costs and survivorship bias, the pre-trade check, the opening-range breakout, calibration and
    conformal ranges, the "why" card), the guide and its screenshots, a review against the rules, one combined demo.
- **DT17 — The open items of DT16's review.** *Opus 5.5, high.* Asked for by the user on 2026-12-11.
  - Safety first: no Alpaca host at all in `.claude/skills` (F17).
  - The desk's Odds step follows the journal's rule (the drawing's entry on the last closed bar).
  - D12: "Beats the constant" only when a Diebold-Mariano test (HAC, lag h - 1) says so at a confidence of
    Settings > Probabilities (95% one-sided); else "Cannot tell yet". D7: each source's Brier beside the
    constant's on the same rows, and its skill.
  - DT-22: a gap through the stop holds no MFE on that bar (the bars before it only).
  - The scan's "expired" a step early; the review's wording rows; the History tab's A6, A8, A10, A11; the skills'
    F5, F8, F9, F10, F13, F14, F16, F19.

## Questions still open (asked before DT1)
5. **Sides** (answered before DT1, below): long only, like the pack, or long and short, like the Trade plan?
6. **Limits' units:** in dollars (the pack's $50 a trade, $150 a day), in % of the account, or both?
7. **The verdict's thresholds** (answered before DT1, below): the pack's 5 and 15 points from break-even, or a confidence interval on the hit rate
   from the number of firings (a small n says "too few")?
8. **Sampling:** keep the Trade plan deterministic (every window once), or add the pack's random replays with a seed?
9. **New sources:** SEC EDGAR (8-K filings, earnings facts) and the House Clerk: yes, no, or later? DT9 and DT10 stay
   optional until answered.
10. **Earnings dates:** from where (Alpaca's corporate actions, the news, a manual date per symbol)?
11. **Where the tools live** (answered for DT1, below): inside the Trade plan drawing and the Research tab, or a new Day-trade view (DT14) only?
12. **The ticket's end:** to ChartLab's own paper account with a confirm, or no hand-off at all?
13. **A bar that touches both levels** (answered before DT1, below): the stop, like the pack (conservative), or the Trade plan's bridge?
14. **The PDT guard:** the pack says FINRA removed the $25,000 pattern-day-trader minimum (Regulatory Notice 26-10,
    effective 2026-06-04, phased in until 2027-10-20). Keep an optional guard, off by default, after checking the
    notice, or leave it out?
15. **The order of the rounds:** as above, or the user's own (for example DT1, DT4, DT5 first)?
16. **Merged sessions:** the "Session" column above (S1 to S9), or every round alone?
17. **DT15a's timing:** right away (it needs nothing from DT), after DEF with the rest, or with DT15b?
18. **The skills' scope:** the eight of DT15a, or fewer (for example plan, scan and brief first)?
19. **Kelly's fraction and the ladder's caps:** half Kelly by default, and which caps for thin, moderate and strong?
20. **The journal's scope:** the user's own decisions only, the models' too, or both side by side?

## Answers (before DT1)
Asked on 2026-12-06, before DT1 was built (questions a to l of the user's brief, and three the code raised).

| # | Question | Answer |
|---|---|---|
| a | Which setups | An ORB (the first closed bar beyond the opening range), a close crossing a typed level, and a strategy's entries (Python files and the Strategy tab's rule strategies; only its entries count, the exit is the drawing's stop, target and horizon). The five daily rules wait for DT6, which builds them as strategies (one implementation); DT1 then reads them as strategies |
| — | The drawing's levels on a past firing | As multiples of the volatility, like the Trade plan's paths: the drawing's distances in units of today's per-bar volatility, applied at each firing in units of the volatility of its own bar |
| — | The entry price | The next bar's open (the engine's `next_open`, ADR 0038): the firing is seen at its close and bought after it |
| b (5) | Sides | Long and short, from the drawing as in the Trade plan (a short ORB breaks the range's low; a strategy's short side is its `short_entry`); a short's borrow is not charged, and the screen says so |
| c (7) | The verdict | Both: the Wilson interval of the hit rate against the **net** break-even decides (significant above, below, or cannot tell; a small n gives a wide interval), and the pack's 5 and 15 points from break-even grade it (near, above, well above). The confidence is a setting, 95 % by default, from 80 % to 99.9999 % (the user's addition) |
| d (13) | A bar that touches both levels | The stop in the verdict (conservative, as the pack); beside it the same numbers with the Trade plan's Brownian bridge splitting those bars, and how many there were |
| e | Overlapping firings | A firing counts only once the previous one is closed (as a trader and the engine would; it keeps the firings independent for the Wilson interval) |
| f | The exit when neither side is hit | At the close of the drawing's h-th bar on every interval; on intraday bars also at the session's close (an early close included), whichever comes first, and no firing in the last 15 minutes (the Day profile). A flat-by time of the user's own is DT2 |
| g | The recent window | 60 days on intraday bars and a year on daily and longer bars, both settings |
| h | Costs | The engine's own cost model (B3): commission (the backtest's default) and slippage, and the measured spread by time of day (A2b, `paid` by default) once the symbol's table is ready; the three are fields of the History tab. With no table (or on daily bars) the screen says the spread is not charged, never an invented number |
| i | The split | G1's map: three regimes by the volatility's percentile above or below 50 (3 × 2); a cell needs 20 firings before it shows numbers, else n only (a setting) |
| j (11) | Where | A History tab inside the Trade plan panel, beside the plan (the Research tab is cross-symbol) |
| k | Multiple comparisons | A count kept in `app.db` per symbol, added to only by Run: each distinct configuration (setup, its params, side, levels, horizon, interval) once. The Wilson interval is widened by Šidák for the m configurations tried, and m is shown. B4's Deflated Sharpe and PBO work on Sharpes and on a matrix of configurations, so they do not apply to one setup's hit rate |
| l | Settings | By kind: the analysis knobs (recent windows, the confidence, the 5 and 15 points, a cell's minimum, the 40 % "neither" line) in Settings › Day trading (section 18); the History form (the setup, its params, the costs) gets Save as my default and Reset to app default (`my_defaults`) |
| — | The random bar | Every eligible bar (the same hours and side) through the same engine: the same exits, costs, tie rule and horizon; the lift is the difference of the mean net R, with its t-statistic |

## Answers (before DT2/DT3)
Asked on 2026-12-06, before DT2 and DT3 were built (one session, S2; the user's brief and four the code raised).
DEF6 was not in work (DEF0 to DEF2 done, DEF3 next).

| # | Question | Answer |
|---|---|---|
| 8 | Sampling | Deterministic: every window of the same time of day once, no random draws (the standing rule, ADR 0012) |
| — | ± k | ± 2 bars around the entry's time of day (a setting); about 41 × 5 ≈ 205 paths in a 60-day window, against the plan's minimum of 100 |
| — | Flat-by | The exchange's close from its calendar, early closes included (default); or a time of the user's own on the exchange's clock (New York), the earlier of it and an early close (a setting) |
| — | Where | A "Same time of day" mode inside the Plan tab; off, no number changes; "Still open at flat-by" and the fan show only when it is on |
| — | History and my flat-by | Yes: the History tab also exits at the user's flat-by, and no entry in the 15 minutes before it. With the close as flat-by the History tab's numbers and its trial key are unchanged |
| — | The horizon in the mode | The earlier of the box's width (h bars) and flat-by, as History does; "Still open at flat-by" counts the paths flat-by stopped before h |
| — | The fan | Over the paths still open at flat-by, as % from the entry and as prices, in a table on the Plan tab (no drawing on the chart) |
| — | Heat map and calibration | The heat map follows the mode (the same paths as the chances); the calibration stays as today, with a note |
| — | A rule in the drawing | Moves the stop and target points once (an Apply button); nothing new is stored in the drawing |
| — | Default rule | Manual, as today (a new drawing changes no number); when a stop rule is chosen the target is offered at 2 R (a setting) |
| — | MAE/MFE percentiles | Stop beyond the winners' 90th MAE percentile, target at all firings' 50th MFE percentile (settings); from the History tab's last Run on the same drawing (no new trial), marked in-sample with its n |
| — | Spread floor | 3 × the measured spread at that time of day (A2b), blocking, with the reason and the nearest stop that passes (a setting); "not checked" without a table or on daily bars |
| — | Opening-range stop on daily bars | Disabled with "intraday bars only"; the %, K × ATR and price rules work on every interval |
| — | Opening range's length | The History tab's Minutes (15 by default); an entry before the range ends is refused with the reason; a short's stop is the range's mid or high |
| — | Stop rules' numbers | K = 2 on ATR(14) of the bars up to the entry, 1 % for the % rule (form fields, with Save as my default) |
| — | Settings | As DT1 (answer l): the analysis knobs (± k, flat-by, the target's R, the percentiles, the spread multiple) in Settings › Day trading; the exit form (the rule, K, %) in `my_defaults` |
| — | The recent window | `recent_days_intraday` of DT1, shared |

## Answers (before DT4/DT5)
Asked on 2026-12-06, before DT4 and DT5 were built (one session, S3; the user's brief and the questions the code
raised). DEF6 was not in work (DEF0 to DEF4 done, DEF5 next). Found in the code first: AG4's `Limits` and `admit`
gate an agent's entries (kept as they are); the board's `portfolio_of` shares a capital over five tickets but sends a
cut's excess to cash (no buffer, no redistribution, no minimum slice), so DT4's budget split is new; a ticket's size is
the engine's (`position_at`); the Trade plan sizes on one limit (Account × Risk %); DT1 already gives the Wilson
interval widened by Šidák; PBO is computed only by a strategy's sweep (`/api/evaluate`) and stored nowhere; Alpaca's
free SIP data is 15 minutes and a second behind, IEX's trades are live (A3); the paper accounts' journal is written
only by the model's deterministic run (AG2, AG3).

| # | Question | Answer |
|---|---|---|
| 6 | Limits' units | Both: each limit has a % of the account and a $ field, either may be off, and the stricter decides; the table says which |
| — | The account and the cash | A size and cash in Settings › Day trading, and optionally a ChartLab paper account (read only: its equity and cash in dollars, its positions and today's fills). The drawing's own Account and Risk % and its line stay as they are |
| 19 | Kelly | Half Kelly by default (a setting): f = ½ · max(0, p̲ − (1 − p̲)/b), b = W̄ / \|L̄\| net, p̲ the lower bound of DT1's Wilson interval widened by Šidák at DT1's confidence (95 %). Binary on the target and stop exits; a line shows the share of "neither" firings (not in the edge), warned above DT1's 40 % |
| — | Kelly in the table | A fifth limit row; 0 is "No edge at the lower bound" and DT5 blocks it, with the fix (more firings, or a wider edge). With no History Run the row is "not computed" and the Thin cap applies |
| — | The ladder | Strong: n ≥ 100, the interval's width ≤ 0.15, agreement, PBO ≤ 20 %; Moderate: n ≥ 30, width ≤ 0.30, agreement, PBO ≤ 50 %; else Thin. Agreement: the recent window's hit rate inside the all-history interval, with at least 10 recent firings. All settings |
| — | The ladder's caps | A share of the max loss a trade: Thin 25 %, Moderate 50 %, Strong 100 % (settings) |
| — | No PBO, no Run | No PBO (an ORB, a level, or a strategy with no sweep): the criterion is skipped and the screen says "not measured". No History Run of the drawing: Thin, "no history run" |
| — | Defaults | Max loss 1 % a trade and 3 % a day; the position cap 25 % of the account; the largest order $25,000; the cash buffer 5 %; reward:risk at least 1.5; 5 trades a day. The $ fields are off except the largest order |
| — | The fresh price | IEX's live last trade (A3; a coin's quote midpoint), else the newest bar's close in the cache; its source and age always shown; at most 15 minutes old (a setting) |
| — | The re-size | Only for an immediate entry (at the close): the worse for the side (long: the higher of the plan's entry and the fresh price; short: the lower); refused when reward:risk falls under the minimum ("the move already happened"). A resting order sizes at its own price, with a line when the fresh price is already past it |
| — | No fresh price | DT4 sizes at the plan's entry with "no fresh price (… old)"; DT5 blocks on the price's age, the fix being to check again when the price is fresh |
| — | The day's entries | A manual list, "Today's entries", in `app.db` (symbol, side, entry, stop, units); a ticket that passes is added with a confirm. With a paper account chosen, its fills of the day count too, at the engine's stop |
| — | No stop | An account's position without an engine stop counts its 1-day 99 % VaR (`sizing.var99` on daily bars), marked "no stop: 1-day 99 % VaR" |
| — | Correlation | The day's risk stays ΣL (the sum of the losses at the stops). The correlated bet of the new ticket, L_new + Σ ρ⁺ · L_open with ρ⁺ = max(0, s_i s_j ρ) on 60 days of daily returns, is checked against the max loss a trade and caps DT4's size (a sixth row). Correlation can only turn PASS into BLOCK |
| — | The entry window | 09:45–15:30 New York (settings); on an early close the end moves to the close less the same margin (30 minutes: 12:30), from the session clock; a coin has none (stated); futures, forex and Tel Aviv "not checked" (ADR 0124) |
| — | Duplicates | The same symbol, the same side, the same trading day (the list or the account); the other side is an exit, only warned |
| 14 | PDT | No guard. FINRA Regulatory Notice 26-10 (published 2026-04-20, effective 2026-06-04, phased in until 2027-10-20) removed the day-trade count and the $25,000 minimum (the Intraday Margin Standard); the Learn page says so |
| 12 | The ticket's end | "Add to today's entries" with a confirm. The paper accounts are read only: a manual fill cannot enter a model's journal without breaking its hash and reconciliation; a hand-off to an account waits for DT14 |
| — | The budget split | A new function (`app/analysis/budget_split.py`), only in the Check tool's list: the buffer off the top, weights (equal or typed) renormalised, the position cap with its excess shared out, slices under 2 % of the budget or $500 (the stricter) dropped and shared out. AG4 is not changed |
| — | Where | A third tab of the Trade plan, "Size & check" (the limits' table, Kelly, the ladder, PASS / BLOCK, Today's entries, the list); BLOCK disables "Add to today's entries" and shows every reason with its fix. The agents' tickets show the deciding limit and the check, read only; AG4 does not change |

## Answers (before DT6/DT7)
Asked on 2026-12-06, before DT6 and DT7 were built (one session, S4; the user's brief and the questions the code
raised). The pack's own definitions were read first (`trader-scanner`, `trader-entry`, `trader-alerts`). DEF8 (the
alerts' timings) was not in work. Found in the code first: DT1's `orb_firings` (the first close of a session beyond
its opening range) and the `opening_range` indicator; Python strategies read by one loader (`PythonStrategies`) that
the screener, the backtester, the agents and DT1 all use; `AlertService` with price and indicator rules, `once` and
`every`, one `alerts/state` document, 100 alerts and the stream's cap of 30 symbols.

| # | Question | Answer |
|---|---|---|
| — | Oversold bounce | As the pack: RSI(14) under 30 on the bar before, and today's close above yesterday's (the length and the line are params) |
| — | Bull flag | The pack's flag and a breakout: from close[t−15] to close[t−5] up more than 10 %, the 5 closes before t inside 5 % (max/min − 1), and the close at t above the flag's highest close (closes only, as every daily rule; all params) |
| — | When a rule fires | On every bar its condition holds (as the pack): the screener shows every symbol that matches today; DT1 and the engine count an entry only once the previous one is closed |
| — | Where the rules live | Built in, read only: Python files inside the backend (pyright strict, golden tests), listed by the loader beside `strategies/` with a Built-in tag; the screener, the backtester, the agents and DT1 read them unchanged |
| — | The ORB scan's range | 15 minutes on 5m bars (a setting) |
| — | The volume multiple | Off by default (a setting; the trigger bar's volume against the mean of the range's bars) |
| — | Sides | Long and short, as DT1's ORB (a close above the high, or below the low); the screen picks Long (default), Short or Both |
| — | Expired | At the end of DT5's entry window (15:30 New York; 12:30 on an early close); a trigger after it does not count |
| — | Where | A Scan tab in the side rail's Market group; a click on a row shows the symbol |
| — | Refresh | At each 5m bar's close while the tab is open and the market is open, and a Scan now button (states are on closed bars only) |
| — | Most traded | Relative volume: the volume from the open to now over the mean volume of the last N days (20, a setting) in the same window of the day. Symbols whose mean daily dollar volume over N days is under a minimum ($5M, a setting) are left out. The ranking is a parameter (relative volume or today's dollar volume); a backtest comparing the rankings (ORB on the top K) is a later task |
| — | Symbols | The open watchlist by default; the universe's US stocks and ETFs on request (a setting and a switch) |
| — | A dated alert after its day | Paused and marked Expired; deleted on its own 7 days after its day, so old plans do not fill the 100 |
| — | Flat-by's alert | 5 minutes before the plan's flat-by (a setting; 0 = at it), from DT2's clock, early closes included |
| — | Re-arm | When the price comes back across the level by a distance (0.2 %, a setting): a price hovering on the level does not ring again and again |
| — | % move | 3 % either way from yesterday's close, regular hours only, at most once a day (the default of the dialog, a setting) |
| — | A time alert missed while the app was closed | Rings late, with its own time and "late", only on the same trading day; from an earlier day it does not ring (history never fires) |
| — | Crypto | Time alerts on the UTC clock every day; the opening bell only for US stocks and ETFs (the dialog says why) |
| — | ORB as an alert | Only symbols the user marks: Alert me on a Scan row, and an ORB trigger kind in Create alert; dated to the day, once, checked on closed 5m bars |
| — | The caps | Every alert counts towards 100; Alert my plan is refused whole when its three do not fit, with how many to delete (and Delete expired). Over 30 streamed symbols, a price comes from 1m closes every 15 s, and the row says so |
| — | Alert my plan | In the Plan tab of the Trade plan; dated to the trading day of the drawing's entry, or today's (or the next) trading day when that day has passed |
| — | A time alert on an early close | A "Before the close" box, as the pack: the alert keeps its distance to the close (15:55 → 12:55); without it, a time after the early close rings at the close and an earlier one stays. The box starts ticked for a time after 15:00 |
| — | The volume multiple fails | A later bar may trigger: the trigger is the first closed bar beyond the range that also passes the volume; the row says "closed beyond, volume too low" until then |
| — | Already true when created | The alert is made and stays silent that day (history never fires); the toast says so ("already past today: from the next trading day", "the price is already beyond the stop") |

## Answers (before DT8)
Asked on 2026-12-06, before DT8 was built (one session, S5; the user's brief and the questions the code raised).
DEF5 and DEF8 were not in work. Found in the code first: yesterday's close of DT7's % move alert is
`AlertService._reference` (the last unadjusted daily close dated before the day), the fresh price and its age are
DT4's `fresh_price`; DT5's reasons carry `block` (a warning is a reason that does not block); the Trade plan drawing
ends at the h-th bar (the box's width) or at DT2's flat-by, the earlier; it has no time stop of its own. Alpaca's
corporate actions have **no earnings type** (the types are splits, dividends, mergers, spin-offs, name changes,
redemptions, worthless removals, rights distributions, reorganizations and partial calls; the user's recording of
A4b has dividends and splits only), so they cannot give an earnings date.

| # | Question | Answer |
|---|---|---|
| 9 | New sources | Later: no SEC EDGAR, no 8-K filings, no House Clerk. DT9 and DT10 are not in this round and stay optional |
| — | The headlines' source | Only what E9 already collects from Alpaca; no new provider and no new heavy dependency |
| 10 | Earnings dates | A manual date per symbol in `app.db`. None, or a date already past, is "unknown", never a silent pass; the latest headlines tagged earnings are shown beside it as context only |
| — | The time of the report | A field: before the open, after the close, or unknown (the default). An unknown time on the entry's or the exit's day warns (conservative) |
| — | Tags | By keyword, whole words, any case, several a headline: earnings, analyst, legal, deal, capital, people, risk, halt, regulatory, macro. No sentiment, no "good" or "bad"; the rules are on the Learn page |
| — | Where | The News tab (tags, a filter, New, the move and the price's age, MOVING, the earnings date) and the Trade plan (the warning in the Plan tab and a reason in Size & check). Not on the Scan rows |
| — | DT5 | A warning, never a block: an earnings date inside the trade, or "unknown", is a visible reason that does not turn PASS into BLOCK |
| — | New since you looked | By symbol, in `app.db`: the newest headline shown when the News tab showed the symbol. New stays until the next time the tab opens on it; a replay never updates it; Mark all seen |
| — | The move | Of the headline's trading day, from the close before it (unadjusted, DT7's one implementation): today's at the fresh price with its age, an earlier day's at its own close; in a replay only up to the cursor. MOVING at 3 % either way (a setting) |
| — | Before the open | As DT7: regular hours only; before the open today's move is "not open yet", with no MOVING |
| — | Agents' tickets | Nothing: the new fields are optional, a ticket without an exit time gets no earnings row, and AG4 and the agents do not change (DT14 may add it) |

## Answers (before DT11)
Asked on 2026-12-07, before DT11 was built (one session, S6; the user's brief and the questions the code raised).
No DEF round was in work. Decided before asking: DT9 and DT10 are not in this round; no new data source and no new
dependency (scipy is not in the project, so isotonic, Platt, the logistic stacking and the conformal quantiles are
numpy only); paper only; F1, G1, AG6, DT1 and DT2 are read, never changed. Found in the code first: F1's P(up) and
expected return are a causal indicator (`forecast`), G1's regime too (`variance_ratio`, `hv_percentile`); AG6's
P(earn) exists only on a saved model's own trades (`Filters`, by the model's name, on its leaderboard symbols);
DT1's History tab gives one full-sample hit rate per Run (a constant or a lookahead as a feature); IRLS
(`meta_models.irls`) and the reliability diagram (`evaluation.reliability`) already exist. ADR 0129 was taken by
DEF5, so DT11's is 0130.

| # | Question | Answer |
|---|---|---|
| 1 | The label | Target before stop on every eligible bar, played through the drawing's exits in its own volatility (DT1's random bar): 1 at the target, 0 at the stop (a bar touching both is the stop, as DT1's verdict); "neither" is not trained on and its share is shown |
| 2 | Where | A fourth tab of the Trade plan, Odds, on the same drawing, with a Run button as History |
| 3 | Minimums | 50 events of the smaller class (target or stop) in a refit's training rows, 100 residuals for a range; Platt instead of isotonic under 500 calibration points; all settings. Under them: "Not enough yet (x of 50 events)", never a number |
| 4 | The adaptive range | Normalised by the volatility: the score is the residual over the bar's per-bar volatility (Yang-Zhang, as DT1), the range its quantile times that volatility; the finite-sample guarantee holds under exchangeability of the scores |
| 5 | A missing input | One model with an "unknown" flag (as AG6: 0 and a flag column); an input known on under 30 % of a refit's training rows is left out, and the screen says why. AG6 enters only when a saved model is chosen, and only its walked (out-of-sample) P(earn) |
| 6 | DT5 | Out of the round: Size & check does not change (DT14 may connect it) |
| 7 | Agents' tickets | Out of the round: the tickets, AG4, the agents and their hashes do not change |
| 8 | Weight zero | Backward elimination by Brier inside each refit's training window (forward-chained, purged folds): a source whose removal does not worsen the cross-validated Brier gets weight 0 exactly, and the screen says "adds nothing: weight 0" |
| 9 | DT1 as an input | Two values a bar: the History form's setup fired here, and the hit rate of its counted firings closed by then, shrunk by Laplace ((wins + 1) / (n + 2)); causal, and not a new trial for Šidák |
| 10 | The ranges' centre | F1's expected return at the horizon, with a zero centre (a random walk) beside it; the calibration residuals exclude the last h bars before each window |
| 11 | The walk | Refits by the calendar: every week on intraday bars, every month on daily; expanding, on rows whose label was known h bars before the window starts (purged and embargoed, as AG6); the calibrator learns only from earlier windows' out-of-sample stacked predictions |

## Answers (before DT12)
Asked on 2026-12-07, before DT12 was built (one session, S7; the user's brief and the questions the code raised).
No DEF round was in work (DEF6 done, DEF7 not started); the round starts at `2d45144`. Decided before asking: DT13 is
not in this round; no new data source and no new dependency; paper only; DT12 only reads and shows: no number of F1,
G1, AG6, AG7, DT1, DT2, DT4, DT5 or DT11 moves; every number on the card comes from the computation, never from
Claude (AG7's words stay apart). Found in the code first: DT11's model is a logistic regression on standardised
columns with an unknown flag per source, so its log-odds split exactly into terms; the drawing's exits are kept in
sigmas of the origin bar's volatility (`kt`, `ks`), so a hypothetical last bar would move every label: the what-if
keeps the exits in sigmas, the fitted model and the calibration map as they are (none of them reads the last bar,
whose label is not known by then), and recomputes only the last bar's inputs; F1's fit reads the last bar's close
only when that bar is itself a refit origin, and then that one fit is redone; DT5's `check` returns only the rules
that failed; every risk row of DT4 is money over the risk a unit and every other row money over the price, so the
stop where the binding limit changes is closed-form. ADR 0132 is the next free number.

| # | Question | Answer |
|---|---|---|
| 1 | The threshold | Break-even before costs, 1 / (1 + R), the number the Odds tab already shows; p at or above it "reaches" it (one rule in the card, the solver and the tests) |
| 2 | Where | A "Why" section inside the Odds tab and inside the Size & check tab, on the same Run and the same request (no fifth tab, no new endpoint) |
| 3 | The hypothetical last bar | Its open stays; its high and low stretch to hold the new close (high = max(high, close'), low = min(low, close')) |
| 4 | Volatility | The last bar's range: its wicks beyond the open and the close times k (k from 0 to a limit), the open and the close kept |
| 5 | The search's range and tolerance | Settings of section 18 (`day_trading.why`), each with a guide line: the close within ± k σ √h of the close (σ the bar's Yang–Zhang), to one tick; the range's k from 0 to a limit, to 0.01; a grid out from the actual value on each side, then bisection on the nearest bracket |
| 6 | The setup's flag in the search | Recomputed on the hypothetical bar for every setup, a strategy included (rerun on the bars up to the origin) |
| 7 | The stop where the binding limit changes | As the screen would size it after the stop moves: the History Run no longer applies, so no Kelly row and the ladder thin |
| 8 | The check's card | Every rule, passed ones included: its value, its threshold, the margin and its state (passed, blocks, warns, not checked); plus the stop at which reward:risk falls under the minimum |
| 9 | A model that does not beat the constant | The card is shown, with DT11's warning (read it as the base rate, not an edge) |
| 10 | Close and range | Searched apart (two rows), no joint map |
| 11 | DT13 | Not in this round |
| 12 | Agents' tickets | Out of the round: the tickets, AG4 and their hashes do not change |

## Answers (before DT13)
Asked on 2026-12-07, before DT13 was built (one session; the user's brief and the questions the code raised). No DEF
round was in work (`origin/main` had nothing new); the round starts at `1226863`; ADR 0133 is the next free number.
Decided before asking: paper only; DT13 only reads F1, G1, AG6, AG7, DT1, DT2, DT4, DT5, DT11 and DT12, and no number
of theirs moves; the agents' journal (`app/agent/journal.py`) is read never and written never; the skill
`/chartlab-journal` (DT15b) is out of the round. Found in the code first: the agents' `order` rows carry no
probability (AG5 calibrates F1's P(up), another event than target before stop); DT1's `play` enters at the next
bar's open with levels in σ of the firing bar, so a decision's typed prices go through the same walk with its levels
given as log distances; Today's entries (DT5) is a `DocumentStore` (updates and deletes allowed) kept 7 days, with
no target, horizon or confidence; `evaluation.reliability`, `calibration.brier` and `volatility.wilson` exist.

| # | Question | Answer |
|---|---|---|
| 20 | Scope | The user's own decisions; beside each, DT11's calibrated probability at that moment, and both reliability diagrams and Briers on the same decisions. The agents' journal is out of the round |
| 2 | What a decision is | A Record decision button in Size & check, Entered or Skipped; both are recorded and scored (a skip has an outcome too). A saved Trade plan is not a decision on its own |
| 3 | The user's confidence | Required, a free whole percent from 1 to 99: P(target before stop by the horizon), the event of DT11's label |
| 4 | Where | A fifth Trade plan tab, Journal (after Odds), listing every symbol's decisions |
| 5 | Neither by the horizon | Out of the calibration (as DT1 and DT11), counted and shown with its R |
| 6 | Append-only | A table with triggers (as `agent_journal`): a decision, its confidence and its numbers never change; a note may be appended; a mistake gets a Void row with its reason, stays visible and leaves the scores |
| 7 | Import Today's entries | No: they have no confidence, target or horizon; the journal starts empty |
| 8 | Bins and minimums | 10 bins of 10 points; a bin shows numbers from 5 decisions, a Brier from 20 closed decisions; under them "Not enough yet" with no number (settings, Settings › Day trading › Journal) |
| — | Entered despite a BLOCK | Only in the journal: Today's entries is not touched (its button stays disabled on BLOCK), so the trade is not in the day's risk, and the screen says so. DT5 never reads the journal |
| — | The entry | An entry now: the open of the first bar opening after the decision (DT1's rule); a resting order: filled at its price only when a bar reaches it within the horizon, else "not filled" (out of the scores). The stop and the target are the typed prices |
| — | Missing inputs and replay | A missing input is stored as null with its reason ("not run", "not enough yet"); DT11 comes from the Odds tab's last Run only when it is on the same drawing and the same last bar; DT4 and DT5 are recomputed on the server at the moment of recording. In Bar Replay the button is disabled |
| — | The constant | For each decision, the target rate of the decisions closed before it, by Laplace ((w + 1) / (n + 2)): no look-ahead |

## Answers (before DT14)
Asked on 2026-12-10, before DT14 was built (one session, S8; the user's brief and the questions the code raised). No
DEF round was in work (`origin/main` held DEF7 and nothing newer; no branch was ahead of it); the round starts at
`4f10379`; ADR 0135 is the next free number and 450 the next demo step. Decided before asking: paper only; the desk
computes no number of its own and only reads F1, G1, AG6, AG7 and DT1 to DT13; the agents' journals and accounts
(`app/agent/journal.py`, ADR 0090) are read never and written never; the decision journal stays append-only and is
written only through `POST /journal`; DT9, DT10 and DT15 are out of the round. Found in the code first: every panel
(Plan, History, Odds, Size & check, News) reads the main chart and its Trade plan drawing through global stores
(`useChartStore`, `useDrawnPlan`, `useChartDataStore`, `useReplayStore`), and a top-level view covers the chart; a
Run's result lives inside its panel (`useMutation`), only a summary reaches `setupRunStore`, so a second mounted
panel would not see it; `SetupRun` keeps no last bar, and Size & check feeds Kelly on the drawing's equality alone,
while `oddsFor` also asks for the same last bar; a Scan row's click only changes the symbol; practice by hand in a
replay already exists (B6, ADR 0049), apart from the journal; `POST /journal` runs DT4 and DT5 again from the size
request, so anything the desk adds to the check must be an optional input of that request.

| # | Question | Answer |
|---|---|---|
| 1 (12) | The end | No hand-off: the trade ends at "Add to today's entries" and "Record decision", as today. No manual paper account and no ticket draft; no new number and no new store (the journal already joins each decision's outcome and R) |
| 2 (11) | Where | A new side-rail tab, Desk, in the Market group beside Scan: the main chart stays visible beside it, and the panel widens to 900 px |
| 3 | The chart | The main chart and the Trade plan drawing on it, as every tab today; no chart of the desk's own, and no existing component is given a chart as a parameter |
| 4 | The order | A guide, not a gate: every step is always open; the desk marks what was skipped and what is missing |
| 5 | Before a decision is recorded | On the desk only: no decision without a History Run on the drawing, and no "Record as entered" while DT5 blocks ("Record as skipped" stays). The Size & check tab is as today (an entry against a BLOCK is recorded only there). A decision the desk allows equals the tab's on the same inputs |
| 6 | DT11 into DT5 | A visible reason only: a warning that never turns PASS into BLOCK (as DT8's earnings date) when p is under break-even, 1 / (1 + R) (DT12's one threshold rule), and only from an Odds Run on the same drawing and the same last bar. An optional input of the size request: without it DT5's answer is what it is today; the Size & check tab sends it too, so the desk and the tab agree |
| 7 | Bar Replay | Read only: the steps show up to the cursor, as the tabs do; "Record decision" and "Add to today's entries" are disabled with the reason. No practice store (B6's practice stays what it is) |
| 8 | Agents' tickets | Out of the round: the desk walks the user's own trade; the tickets stay in the Agents view with "Check against my limits" |
| 9 | How many trades | One at a time: the active symbol and drawing. Another Scan row replaces the trade; the earlier drawing's Runs stay kept by its id |
| 10 | Is the desk's state kept | In memory only: the state is derived from facts already kept (the drawing, today's entries, the alerts, the journal, the news' seen mark); after a reload the History and Odds steps are back to waiting for a Run, as in the tabs. No new table and no new endpoint for it |
| — | When a History Run is stale | By the drawing only (the symbol, the entry, the stop, the target), as Size & check reads it today: a new bar does not make it stale, and the desk says how many bars ago it ran. Odds and the size stay by the drawing and the last bar (`oddsFor`) |
| — | "Done" on a read-only step | From facts only, no "reviewed" tick: news is done when no headline is new since the user looked (DT8's mark) and the earnings date is known, missing when the date is unknown; the session clock and the "why" card follow the steps that feed them (the entry window, the Odds Run, the size) |
| — | From a Scan row to a drawing | A "Draw the plan" button on the trigger step: the chart goes to the symbol on 5m bars and a Trade plan drawing is made, its entry at the last closed bar's close, its stop and target by DT3's opening-range rule and R multiple (the existing endpoint, no new number); the user may move it |
| — | A step's content | A status row (the state, the reason in words, the endpoint's main numbers, the action) that opens to the tab's own component. A Run's result moves from the panel's local state to a shared store, so the desk and the tab show the same Run (a refactor, no change of behaviour) |
| — | Settings | Settings › Day trading › Desk (`day_trading.desk`): the two recording conditions ("Require a History Run", "No Entered on a BLOCK", both on), and a show or hide switch for each step (a hidden step is not shown and not counted as skipped) |

## Answers (before DT15)
Asked on 2026-12-10, before DT15a and DT15b were built together (one session; the user's brief and the questions the
code raised). No DEF round had pushed since DEF9's answers (`origin/main` at `6c9949b`); the round starts there;
ADR 0136 is the next free number and 461 the next demo step. Decided before asking: paper only; the skills only read
F1, G1, AG6, AG7 and DT1 to DT14 through the API and no number of theirs moves; no endpoint changes; the agents'
journals and accounts (ADR 0090) are never written; the decision journal is written only through `POST /journal`;
`/chartlab-earnings` and `/chartlab-congress` are out (DT9 and DT10 were not built); DT16 stays its own round.

Found in the code first (the plan's endpoint names against `frontend/src/api/openapi.json`):
- `/api/evaluate` does not exist: there are `/evaluate/luck`, `/numbers`, `/sweep` and `/walk-forward`. `sweep` and
  `walk-forward` also save an idea, so `/chartlab-backtest` calls `POST /backtest` and `POST /evaluate/luck` only.
- DT2's session clock has no endpoint of its own: it is `GET /trade-plan` with `same_time`, `k` and `flat_by`.
- DT12's "why" has no endpoint of its own: it is the `explain` field of `POST /odds` and `POST /trade-plan/size`.
- DT5's check is the `check` part of `POST /trade-plan/size`; `POST /trade-plan/check-list` is the agents' tickets.
- The move from yesterday's close in `/chartlab-brief` is `GET /quotes` (`change`, `change_pct`, `time`, `stale`).
- Two "read" endpoints write: `POST /setup-history` adds the configuration to the symbol's trial count (DT1's Šidák
  m), and `POST /backtest` and `POST /evaluate/luck` record the run among B4's trials (the DSR). `POST /news/seen`
  moves DT8's "new since you looked" mark.
- A Trade plan drawing keeps its three points (entry, target, stop with times) but not `h` or the interval: the
  screen takes `h` from the box's width on the chart's bars.
- The Planner's forms are kept in the frontend only; the server keeps H3a's scenarios.

| # | Question | Answer |
|---|---|---|
| 1 (18) | Scope | All 18: the 8 of DT15a and the 10 of DT15b |
| 2 | `/chartlab-desk` | No: the desk's step states are a TypeScript function of facts; every step already has its skill |
| 3 | Shape | One shared standard-library helper (`.claude/skills/chartlab-common/chartlab_api.py`: the base URL, problem+json errors, "the app is not running", the number formatter, the write confirm) and a thin script per skill; tests swap its one HTTP function for the app's `TestClient` |
| 4 | Base URL | Fixed: `http://127.0.0.1:8000/api`, no override |
| 5 | Install | From the repo's `.claude/skills`, and `scripts/install-skills.ps1` + `.sh` copy them (the helper too) to `~/.claude/skills`, replacing only `chartlab-*` folders, with `-Remove`; a line in CLAUDE.md's commands table |
| 6 | Python | `uv run --no-project python <script>`: any folder, no venv, no uv-made `.exe`; the SKILL.md names the script by `${CLAUDE_SKILL_DIR}` |
| 7 | Output | A short text and a Markdown table of the screen's main numbers, the API's warnings as they are; `--json` prints the response as it is |
| 8 | Numbers | As on the screen: the helper reads Settings › Numbers and Currency (`GET /settings`) and the symbol's tick (`GET /symbols`), and is a standard-library twin of `app.display.fmt`, tested against `formatVectors.json` and against `fmt` itself. Where the API gives display text, that text is printed |
| 9 | Writes | Alerts (`/chartlab-alerts`: add, pause by `PUT` with `active=false`, delete; `/chartlab-alert-plan`: `POST /alerts/plan`) and the decision journal (`/chartlab-journal`: record, note, void). Nothing else: no drawings, no today's entries, no earnings date, no news seen mark, no agents' journals or accounts |
| 10 | Confirm | Always: without `--yes` a write script sends nothing and prints the request it would send; Claude shows it and waits for the user's yes. The write skills carry `disable-model-invocation: true` (they run only when typed) |
| 11 | Hidden trial counts | Counted as on the screen, and said: a skill's History Run or backtest is a real trial; the output shows m (or the trials) and says the run was counted. A configuration tried before is not counted again |
| 12 | News seen | No: `/chartlab-news` reads only; the mark stays the screen's |
| 13 | Inputs | From the symbol's last visible Trade plan drawing (`GET /drawings/{symbol}`, read only): its prices and entry time; `h` and the interval typed (never computed from the box). A typed value overrides the drawing; with no drawing the typed values are used |
| 14 | `/chartlab-planner` | A request built from the user's words: Claude builds the Market, Withdraw or Equity-plan request by the OpenAPI schema and shows it; the script sends it and prints the API's numbers and notes. Read only, nothing saved |
| 15 | A price's age | The API's time and the age in minutes ("as of 14:32 UTC, 3 min old"; "stale" when the API says so): the age is the clock minus the API's time, not a market number |
| 16 | Never called | In-app Claude calls (`research/explain`, `reviews`, `assistant`, any `propose`, the agents' `why`), running agents (`run`, `reconcile`, `accounts/update`, `pause`, `resume`, `retire`), `backfill`, `bars-cache`, saving settings, drawings, backups. Each script declares its endpoints as data; a test checks each against OpenAPI and against a read and write allowlist |

## Answers (before DT16)
Asked on 2026-12-10, before DT16 was built (one session; the user's brief and the questions the code raised).
`origin/main` held DEF9 and nothing newer; the round starts at `cecd40e`; ADR 0138 is the next free number and 494
the next demo step. Decided before asking: DT9 and DT10 stay optional and out; docs and the review only, plus the
fixes the review finds; no number of F1, G1, AG6, AG7 or DT1 to DT15 moves unless a finding proves it wrong, and then
only with the user's approval and an ADR; no golden model is touched; paper only; no new dependency. Found in the
code first: every topic of DT16's learn list already has a section in a DT page (MAE and MFE, and costs, in
`setup-history`; the session clock in `trade-plan`; Kelly from the lower bound and the ladder in `trade-sizing`;
survivorship in `orb-scan` and `setup-history`; calibration and conformal ranges in `odds`); `guide-shots` takes six
DT pictures (`trade-plan`, `setup-history`, `size-check`, `odds`, `journal`, `desk`) and none of the Scan tab, the
News tab, Alert my plan or Settings › Day trading; the desk's History step says only "The History Run failed", while
the API gives the reason ("no volatility at the entry yet (a month)").

| # | Question | Answer |
|---|---|---|
| 1 | Learn pages | Deepen the existing sections in place (full formulas, a computed example, the honest limits, links to the guide), no page duplicating another; one new index page, "Day trading", that leads to every DT page in the desk's order |
| 2 | The review | DT1 to DT15 against CLAUDE.md, this plan's rules, the ADRs and the answers, and the pack's honest wording (numbers through `format`, no look-ahead, paper only, settings in section 18, tests); every bug gets a failing test before its fix (as Review 3); the register in `docs/DT_REVIEW.md` |
| 3 | The guide | Retake the six DT pictures and add four: the Scan tab, the News tab, Alert my plan and Settings › Day trading; a "Day trading: where to start" section at the top of `desk.md` with the path and links to every chapter; no new chapter |
| 4 | The combined demo | One merged walk in the desk's order (scan, news, trigger, exits, history, odds, size, check, why, alerts, journal, then the skills), deduplicated, numbered from 494; the per-round DT lists move as they are to `docs/history/handoff-log.md` (as UX13) |
| 5 | The documented gaps | Kept documented (in the review and each learn page's Limits); the desk's History step shows the API's reason and its fix (backfill 5m); the check in real market hours is a [market hours] step of the combined demo |

## Answers (DT16's review: the findings that change a number)
Asked on 2026-12-10 after the review (`docs/DT_REVIEW.md`, the "Decisions" table); every finding was reproduced
first. Each fix gets a failing test first and is recorded in ADR 0140 (DT16); no golden model is edited: a changed
step is a new step with its own harness.

| # | Question | Answer |
|---|---|---|
| 1 | Five bugs against an answer or an ADR (DT-D2, D4, D5, D8, D10) | Fix all: a trade closed today counts only in the day's risk and trades, not in the correlated bet; the journal freezes DT11's p only from an Odds Run of the last closed bar (else none, with the reason); the stop flip is none when reward:risk refuses first; History refuses Tel Aviv and futures intraday bars, as the clock does; `skipped` leaves out the drawing's own bar |
| 2 | The skills and the saved settings (DT-D1) | Send them as the screen does: one helper adds the Settings parts each tab sends, and a test per skill compares its request with the screen's |
| 3 | Two thresholds (DT-D3, DT-D6) | A minimum in both: an isotonic end block pools with its neighbour until it holds 20 points (a field of Settings › Probabilities); a daily correlation from under 20 common returns is "not measured" and counts as 1 (the cautious side), said on the screen |
| 4 | The small ones (DT-D9, D11, D12, D13; D7) | Fix the opening range's default (15 minutes everywhere), the both-bar MFE (capped at the target) and the σ window (set by each bar's own rate, so a new bar moves no past σ); the sources' Brier on the same rows and the "beats the constant" minimum stay open (D7, D12) |

## Answers (before DT17)
Asked on 2026-12-11. The user approved the round, DT9 moved to QB7 and DT10 dropped, then answered:

| # | Question | Answer |
|---|---|---|
| 1 | D12: how to say the combined model beats the constant | A Diebold-Mariano test on the paired Brier loss difference, its variance by Newey-West (HAC) with lag h - 1 for the overlapping labels; the lower bound of the skill is shown |
| 2 | D12: the confidence | A field of Settings > Day trading > Probabilities, 95% (one-sided) by default |
| 3 | D7: each source against the constant | The constant's Brier on the source's own rows and the source's skill, two new columns; the combined p does not move |
| 4 | DT-22: a bar that gaps through the stop | Its MFE held stops at the open: the bar's high is never held (the bars before it only; the open is past the stop) |

## Answers (after DT17: the combined review of DT16 and DT17)
Asked on 2026-12-11 after a code review of DT16 and DT17 together (eight findings where the fixes meet):

| # | Question | Answer |
|---|---|---|
| 1 | The six findings that change no number shown (the frontend's odds origin against the journal's closed bar, the skills' Setup history knobs when near = far, the why and journal skills' stale p, the desk's Why step, the sigma window's speed, one message's apostrophe) | Fix all, each with a failing test first |
| 2 | `realized_5m` still sets each bar's month window by the last bar's rate (D13's defect) | Fix as D13: each bar's window by the rate up to it; its numbers move a little (ADR) |
| 3 | A paper trade closed today blocks a new entry as a duplicate | Not a duplicate: it counts in the day's risk and trades only, as D2 |
