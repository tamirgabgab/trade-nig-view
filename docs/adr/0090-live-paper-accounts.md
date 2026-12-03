# ADR 0090 — Live paper accounts in shekels on the real clock

- Status: Accepted (2026-12-03)

## Context
AG2 (`docs/PHASE5_PLAN.md`), the user's second bottom line: one paper account for each trader profile, run by its
model on the real clock, in shekels, from ILS 100,000. The user's answers 34 to 52 (PHASE5_PLAN "The user's answers
before AG2") fix the convention, the cadence, the notifications and the controls. An account must never decide on
a bar still open (except for the Day and Swing profiles on the provisional bars, as the plan says), must not take a
decision twice after a restart, and its equity must equal the engine's on the same bars. Paper only (CLAUDE.md
§10): nothing leaves ChartLab; the market data is Alpaca's market-data API at most (ADR 0040).

## Decision
- **An account is an AG0 agent with an `account` block.** It is a forward agent (ADR 0086) on every symbol its
  model was validated on, at 1/N each (answer 37), plus `Shekels` (capital, `rate` X₀, `rate_day`). A definition
  without the block dumps and hashes as before AG2, so every existing agent keeps its hash. Its journal gains three
  kinds: `pause`, `resume` and `retire`, each at the cursor it took effect.
- **The shekels: a dollar sleeve translated** (answers 35 and 36). The capital C in shekels is converted once, at
  X₀, the Bank of Israel's representative rate of the last day before the start: E₀ = C/X₀ dollars. The engine
  counts in dollars as it always has; the account at moment t is E_t·X_t, with X_t the rate of the last BoI day on
  or before t's UTC day (a retired account: the rate at its retire). The profit splits exactly: trading
  (E_t − E₀)·X_t, the dollar E₀·(X_t − X₀). No rate yet for the day before a start: the start is refused with a
  503 (`data_unavailable`) the panel shows.
- **When a profile decides** (answer 48). Day and Swing decide on a bar as soon as it closes, on the newest bars,
  provisional ones too; Position and Long-term wait `FINAL_S` (16 minutes) for the final bar. An account's cursor is
  now minus its profile's wait, and only bars closed by the cursor are decided. Because the bar cache keeps 1h and
  daily bars up to 15 minutes, the service downloads every symbol of the model again at each decision bar's close
  unless its bars were fetched after that bar was final (`BarService.history(..., fresh_after=...)`, the close plus
  the wait).
- **`AgentService`, a thread like the alerts'.** Every 30 seconds, and on **Update now** (the same code), one step:
  each account not retired runs to its cursor (`advance`) when a decision bar closed since its last run; each
  profile's board is made again when a decision bar closed since the stored one, on the account's model (none: the
  newest), sized on the account's dollars (none: USD 100,000). The journal deduplicates (`_new_rows`), so a
  restart reads what was written and takes nothing twice. A stored board whose model is no longer the one a step
  reads is not served. One lock serves a step and an account's start, so two starts at once make one account.
- **Late** (answer 41): a decision written after the open it was meant for (with `GRACE_S`, 2 minutes) is late:
  the app was closed when its bar closed. A step's late decisions make one summary note for all the accounts; a
  step's on-time ones a note for each account. A board's change of its five (a symbol in or out, an action
  changed) is a note. Problems are logged, not noted.
- **Pause, Resume, Retire** (answer 46). A pause stops new entries from its cursor and cancels an entry order still
  resting; a position held keeps its exits. The pause is part of the deterministic run: the signals of a paused
  bar are masked, so a run from the start gives the same journal. Retire runs the account to that moment and stops
  it for good; its view holds nothing (sold) and every trade closed. A reset is a retire and a new account; the
  old ones stay in the history.
- **A fixed bars a year.** The engine's estimate of bars a year over the bars traded moves with every new bar (and
  with it each past bar's borrow cost), so a live account uses the year of bars before its start, fixed.
- **The view during a session** (answer 47): the account at its last run, and a provisional layer over it:
  positions marked at the newest minute's close, and a market order due at the open shown filled at the session's
  first minute's open. The layer never sizes a new entry: its units come with the engine's next run.
- **Short only is a third leaderboard side, when asked** (answers 38 and 42). "Short only too" walks each family
  with a short side short only as well; an axis of the side a variant drops stays at its first number, so no
  configuration is tried twice. It is off by default: half as many trials again would deflate every row's Sharpe, and
  a run with the same choices gives the same numbers as before. A saved model's name says its side,
  "<Profile> — vN · long only | long+short | short only", short enough to fit a document name (60 characters, no
  slash) with the "no edge" mark.
- **An account refuses a model with no edge** (one saved as "does not beat buy-and-hold"): the plan for it is to
  hold the index.
- **The background backend** (answers 44 and 50): `install-agents.ps1` installs the "ChartLab agents" scheduled
  task, weekdays from 15:00 for 9 hours every 15 minutes; `agents-background.ps1` keeps a hidden backend running
  while none is (no foreground window, no background one, no answer on `/api/health`). The desktop shortcut's
  `dev.ps1` takes over: it stops the background backend and writes its own PID file; a PID file holds the process's
  start time too, so a reused PID is never taken for the backend.
- **The Accounts tab**, the third of the Agents view (answer 51): the four profiles as cards, the chosen account
  below (equity, since start, today, trading, the dollar, ₪ per $; the curve against buy-and-hold; positions,
  orders waiting, closed trades, the journal with its late badge; Pause, Resume, Retire, Reset), its earlier
  accounts, Start an account (a side, a model of that side, the amount), and Update now. Notes show as toasts and,
  while the page is hidden, browser notifications; the last one seen is remembered.

## Consequences
- The account's number is the engine's: a run from the start on the same bars gives the same journal and equity
  (tested on a fake clock with bars arriving one by one, a restart in the middle).
- The board of the Recommendations tab is stored by the service and shown at once with its time; a past day ("As
  of") is still computed on request.
- A decision is as fresh as the providers: a provider that returns a bar only once complete can delay a Swing
  decision by up to the cache's 15 minutes (it is then marked late).

## Not done
Reconciliation against the final bars (AG3), a recommended portfolio and the risk manager (AG4), the band the
backtest expected and an honest evaluation (AG5), ML (AG6), Claude (AG7), Tel Aviv shares, crypto accounts, and
everything the plan marks "not planned" or "out of scope".
