# Claude skills

ChartLab comes with Claude skills: slash commands for Claude Code (`/chartlab-plan`, `/chartlab-check` and
sixteen more) that ask the running app for its own numbers. A skill answers with the same numbers as the screen,
written the same way (Settings › Numbers), because it reads them from ChartLab's API. It computes none of its own.

Paper only: no skill calls a broker, an order or an account endpoint, and none reads your API keys. A skill that
writes (an alert, a journal entry) first shows the request and sends it only after you say yes.

## Installing the skills

- **In the ChartLab folder:** open Claude Code in `$HOME\chartlab` and the skills are there (`.claude\skills`).
  Type `/chartlab-` to see them.
- **Everywhere:** `.\scripts\install-skills.ps1` copies them to `~\.claude\skills`, so they work from any
  folder. It replaces only the `chartlab-*` folders, so run it again after an update. `-Remove` deletes them.
- **What they need:** ChartLab running (the desktop shortcut, or `.\scripts\dev.ps1`) and `uv`. A skill runs its
  script with `uv run --no-project python`, which needs no virtual environment and no `.exe` of its own (Smart
  App Control).
- When ChartLab is not running, a skill says so in one line and stops.

## The skills

Every skill that reads a plan takes the symbol's last Trade plan drawing (its entry, stop, target and entry
time). Typed `--entry`, `--stop`, `--target` and `--time` override it. The drawing keeps no holding time or
interval, so type `--interval` and `--h` as the chart shows them. `--json` prints the API's answers as they are.

**Over the screens (DT15a):**

- **/chartlab-plan:** the Trade plan's odds, E[R] and Kelly for a drawing, with the walk-forward calibration
  ([Trade plan](learn:guide-indicators-and-analysis#trade-plan)).
- **/chartlab-scan:** one strategy's rules on the last closed bar of every symbol of a watchlist.
- **/chartlab-brief:** a watchlist's moves from yesterday's close with each price's age, the newest headlines,
  the halts and the regime on daily bars.
- **/chartlab-backtest:** a strategy's backtest on one symbol beside buy-and-hold, then its luck and deflated
  Sharpe. The runs count among the trials, as the Strategy tab's do.
- **/chartlab-risk:** the volatility cone and its forecast, VaR and ES by method, and their backtests.
- **/chartlab-alerts:** list the alerts and what fired, or add, pause, resume or delete one (asks first).
- **/chartlab-agents:** the paper accounts and the agents' boards, read only.
- **/chartlab-planner:** a Market, Withdraw or Equity-plan run from a plan you describe in words. Nothing is
  saved ([Planner](learn:guide-planner)).

**Over the day-trading tools (DT15b):**

- **/chartlab-history:** the setup's own history against the net break-even
  ([History](learn:guide-indicators-and-analysis#setup-history)). A Run counts a trial on the symbol.
- **/chartlab-session:** the plan on the paths from the same time of day, to flat-by.
- **/chartlab-size:** the size, the limit that decided and the evidence ladder
  ([Size & check](learn:guide-indicators-and-analysis#size-and-check)). Nothing is added to today's entries.
- **/chartlab-check:** PASS or BLOCK with every reason and its fix.
- **/chartlab-orb:** the opening-range breakout scan with Settings › Day trading's scan and entry window
  ([Scan](learn:guide-chart#scan)).
- **/chartlab-alert-plan:** the stop, target and flat-by alerts from a drawing (asks first;
  [Alerts](learn:guide-chart#alerts)).
- **/chartlab-news:** the headlines with their tags, which are new, the day's move and the earnings date
  ([News](learn:guide-indicators-and-analysis#news)). It never marks a headline as seen.
- **/chartlab-odds:** the calibrated probability, whether it beats the constant, and the conformal ranges
  ([Odds](learn:guide-indicators-and-analysis#odds)).
- **/chartlab-why:** the odds' and the size's "why" cards.
- **/chartlab-journal:** the decision journal and your calibration, or record a decision, a note or a void (asks
  first; [Journal](learn:guide-indicators-and-analysis#journal)). Your probability is yours to type.

## What a skill never does

- Change a number: every value is the API's, written as Settings › Numbers says (at most 2 decimals, a price by
  its tick, statistics with 3).
- Call anything but the app on this machine (`127.0.0.1:8000`), place an order, or read `.env`.
- Write the agents' journals or accounts, the drawings, the settings, today's entries, the news' seen mark or
  an earnings date.
- Call Claude inside the app (Research's explain, reviews, the assistant), or run or pause an agent.
