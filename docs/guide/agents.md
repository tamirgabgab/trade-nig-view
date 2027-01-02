# The paper agent

The Agents view turns a profile's saved model into orders you can read: what the model would do on each of its symbols
after the last closed bar, and how it would have done since a day you chose. It has seven tabs: **Home** (what waits for
you, every paper account in a row, and every rule from an idea to a retired account), **Recommendations**
(what a profile's saved model would do, written as orders), **Ranking** (what tends to come before a better return
within its sector), **Accounts** (one live paper account in shekels for each profile, portfolios of several models,
and [trend portfolios](#a-trend-portfolio)), **Research agent** (a search for conditions worth watching), **Paper agents** (a model run over a window of the past, or forward from a day) and **Reviews** (Claude's
reviews of a profile's paper records).

Every order, fill and profit here is the backtest engine's, run on the same bars and rules as a backtest in the
[Strategy tab](learn:guide-strategies#the-backtest); the statistics around them (the evidence, the band, the
meta-label filter) are measured on those records, and Claude's words use only their numbers. The agent sends no order
anywhere: see [Paper only](#paper-only).

## Opening Agents

- **Agents:** the button in the top bar's **Views** group, or "Go to agents" in the command palette. **Chart**
  returns to the chart.
- **Home**, **Recommendations**, **Ranking**, **Accounts**, **Research agent**, **Paper agents** and **Reviews** (the
  **Agent pages** tabs): the view opens on Home, then on the tab you left. Settings › General ›
  [Agents opens on](learn:guide-settings#general) picks another. An old address of the Stages tab opens Home, and one
  of Sectors › Agent opens Research agent.
- The view opens on the profile shown elsewhere (see **Profile** below); when that profile has no saved model, it
  opens on the profile of the newest saved model instead, unless the address names the profile or a saved model
  led there.
- **The address:** the browser's address names the tab and, in Recommendations, Accounts and Reviews, the profile
  (`#/agents/accounts/long_term`, for example), so a reload or a bookmark opens the same place, and **Back**
  returns to the view or tab before (a change of profile adds no step).
- The **?** at the top opens the section of the tab on screen.
- Recommendations, Accounts and Paper agents read a **saved model**: a strategy saved from a profile's
  [leaderboard](learn:guide-strategies#the-leaderboard) with **Save as vN**. A strategy you saved yourself has no
  symbols it was validated on and no evidence, so it is not a model here. A profile with no saved model shows "No
  saved model for the … profile" and **Open the leaderboard**, which opens the Strategy tab where it is run.
- A leaderboard's **See its recommendations** and **Start an account** (after **Save**) open this view on that model
  ([The leaderboard](learn:guide-strategies#the-leaderboard)).
- The side panels (**Start an account**, **Start a portfolio**, **New paper agent**) close on `Esc` or the browser's
  **Back**, as **Cancel** does, and give the focus back to the button that opened them.

## Paper only

ChartLab trades on paper only. No tab sends an order to a broker, an exchange or anyone else, and ChartLab calls no
trading or account service at all: its only broker connection is Alpaca's market data, read for prices
([Data](learn:guide-data#the-sources)). An "order" in this chapter is a line in ChartLab's own records; a "fill" is
the price the engine says that order would have got, by the rules of [How orders fill](learn:guide-strategies#how-orders-fill).
The money in an account is a number in ChartLab's database.

A recommendation is a model's output, not financial advice: acting on one outside ChartLab is your own decision, and
nothing in ChartLab follows up on it.

## Home

![Agents › Home on the test data: nothing waits, one paper account in its row, every rule by its stage and the failure log, folded](img/agents-home.png)

**Home** says what waits for you, how each paper account does, and how far every rule got. Nothing is set here and
nothing is sent: each line is read from the accounts, the boards, the saved models and the research agent.

- **Waiting for you:** a line for each thing only you can do or should know before the next open; a click opens its
  place.
  - an account that its [stop rule](#the-stop-rule) paused (resume it or retire it) or the
    [kill switch](#limits-and-the-kill-switch) stopped (retire it, or reset it). An account you paused yourself is not here;
  - a rule or a saved model that passed its board and its robustness check and has no paper account yet.
    One whose profile already runs an account is not here: its line below says to retire that account first;
  - the [research agent](#research-agent)'s proposals you have not answered;
  - what each account buys and sells at its next open, or at the price its order waits for.
  
  "Nothing waits for you." shows only when every account was read.
- **Paper accounts:** a row for each account that is not retired; its name opens it.
  - **Worth** and **Profit:** now, in shekels, and the profit in percent of the starting amount.
  - **Bought and held:** what the same symbols, bought once at the start, made over the same sessions.
  - **Its record:** a small curve of its worth since it started.
  - **Against its band:** **Inside**, **Above** or **Below** what its rule's past expected ([Track record](#track-record));
    "Not judged yet" under 60 sessions or until their bars arrive, "No band" when its rule has none.
  - **Sessions to 60:** the sessions left until the record can be judged, or "Reached". An account that was
    stopped shows a dash.

### Every rule by its stage

Every rule in one list, by how far it got:

| Stage | What is in it |
|---|---|
| **Ideas** | the research agent's proposals, and rules that wait for their board to run |
| **Tested** | rows that did what their board asks out of sample, and saved models, with no account yet |
| **Paper accounts** | the accounts that trade on paper, paused and stopped ones too |
| **Retired** | the accounts you ended, with your reason |

- **Bot:** a click opens the place where its next step is done: the board, the account or the proposal.
- **From**, **Side** and **Judged by:** its board or the research agent, its side, and what its board asked of it (to
  beat holding, or to cut risk).
- **Next:** what it lacks to move on: "Run the robustness check", "Open a paper account", "Add the stop rule", how
  many more sessions its record needs, or why its board did not rank it (too few trades).

### The failure log

Under the stages, folded: its heading says how many rules fell and when the last one did, and a click opens it. A line
for every rule that fell, so that the same rule is not tried again as if it were new:

- **Fell at:** **Out of sample**, **Holdout**, **Robustness check**, **Paper account** (you retired it) or
  **Dismissed by you**; **On**, the day; and **Why**: the numbers that failed, or your own words.
- **Runs:** in how many runs of its board the rule was tried. Another run updates the line and adds none. A rule that
  passes out of sample in a later run keeps its line, with the day it passed.
- One line for each rule, side and role. On its board, such a row says **Fell before**, with the stage and the day.

## Recommendations

![A profile's recommendations: the list and the chosen one in full](img/agents-recommendations.png)

The **Recommendations** tab shows what one saved model would do on each of the symbols it was validated on, after the
profile's last closed decision bar. Each symbol is a separate run of the model, from the symbol's first bar to that
bar, on the capital over the board's count (five at first: [Settings › Agents](learn:guide-settings#agents)'s
**Recommendations a board**). Whatever that
run leaves after its last close is the recommendation: an order waiting, or a position held.

- **Profile:** Day, Swing, Position or Long-term. The Leaderboard, Recommendations, Reviews and Accounts show one
  profile together: a pick in any of them (or in the Strategy tab) shows that profile in the others, and ChartLab
  remembers it. Each decides on its own bars (see [Trader profiles](learn:guide-strategies#trader-profiles)).
- **Model:** the profile's saved models, the newest first. Recommendations read on request read the newest unless you
  choose another (the scheduled run's, below, read the account's); a leaderboard's **See its recommendations** chooses
  the model it saved.
- **Capital** (dollars, Settings › Agents' **Board capital**, 100,000 at first): each recommendation is sized on it
  over the board's count.
- **As of** (with **Choose As of on a calendar**): a past day. The recommendations are then the ones the model would
  have made at the end of that day, on the bars as they were known then. Empty: the last closed bar now. **Last closed
  bar** clears the day.
- **Refresh:** reads the recommendations again.
- **The status line** above the list: the profile, its decision bars, where the recommendations come from ("the last
  closed bar", "as of …", or "made by the scheduled run at …"), how many recommendations are beyond the count, how many
  symbols have nothing to do, and the symbols that could not be read, with the reason.
- **The recommendations the Accounts run made:** while a backend runs (ChartLab open, or the hidden one of
  [Running the live accounts](#running-the-live-accounts)), each profile's recommendations are made again at each of
  its closed decision bars (see [Accounts](#accounts)). The tab opens on them: on the model of the profile's account
  (none: its newest model), sized on the account's dollars (none: Settings › Agents' **Board capital**). Changing a field or **Refresh** reads them
  on request instead.
- **The list** (**Recommendations**): one line a recommendation, with its symbol, its action, its expected value after
  costs and the order in a few words. `↑` and `↓` move along it. The chosen recommendation is shown in full beside it.
- **The order of the list:** what needs an action first (an entry, a close, an order waiting), then what is held;
  within each, the higher expected value first (a recommendation with none last), then the model's holdout result on
  the symbol above buy-and-hold. The evidence is shown but does not reorder.
- **No edge found: hold the index:** a model saved "(does not beat buy-and-hold)" or "(does not cut risk)" gives no
  recommendation. The tab says the **Rule** it was judged by and where it failed (out of sample, on the holdout or in
  both). A model run to beat the index: on one account of its symbols, a higher return a year than holding them. One
  run to cut risk: a better Sharpe than holding them, and a deepest fall within its run's share of holding's. One saved
  before those roles: more than half its symbols beat holding them. Below are its evidence (out-of-sample and holdout
  symbols that beat buy-and-hold, its account's return and deepest fall against holding's, the median Deflated Sharpe)
  and **Open the leaderboard**, which opens the Strategy tab to run it again.
- "Nothing to do on the model's symbols": every symbol is flat with no order.

### Reading a recommendation

A recommendation is written like an order an investor would place, and every price on it is the engine's own. This section
says where each part is; [Reading a recommendation](learn:reading-a-recommendation) says what each number does and
does not tell you.

- **The head:** the symbol and its name, and the action:
  - **Buy** or **Sell short:** an entry for the next session or bar;
  - **Reverse:** close the position held at the next open, then enter the other side;
  - **Close:** close the position at the next open (the reason: its exit rule, its time stop, the other side's
    entry, or the session's end);
  - **Hold:** keep the position; nothing to place.
  
  In the list, **Waiting** marks an entry order placed at an earlier close and still resting. Beside the action in
  the head, **In-sample** marks a bar within the data the model was chosen and checked on (its leaderboard run up
  to the holdout's end: the holdout took no part in the choice, but the model was tested on it, so its result
  there is no longer unseen).
  **Bar not final yet** marks a bar that may still change (today's bar before the final data arrives; see
  [How late each one is](learn:guide-data#how-late-each-one-is)).
- **The key line:** the order in one sentence, such as "Buy 37 AAPL at 228.40 or lower", and under it the stop, the
  targets, the money at risk and how long the order is valid. Then the close it was made on.
- **The key numbers**, under it: the **Expected value after costs** (below, with the forecast) and how far the model is
  proven: its **Deflated Sharpe**, its **Track record** against the length it needs and its **Holdout, a year**
  ([The evidence](#the-evidence)).
- **Order:**
  - **Type:** market, limit, stop, stop-limit, limit on the open or limit on the close
    ([How orders fill](learn:guide-strategies#how-orders-fill) says when each fills and what it pays). A hold has
    none ("the position is kept").
  - **Price** (a limit's limit or a stop's stop) and **Limit** (a stop-limit's limit).
  - **Valid:** a market order is for the next open; a priced order rests for the day, a number of bars, or until
    cancelled, as the model's entry says.
  - **Made at:** the bar whose close made it.
  - **Held:** the position kept: its side, since when, at what price and its change since.
- **Exits:** the stop, the target, a second target (with the share the first one closes), the trailing stop's level
  now, the price that moves the stop to the entry (break-even) and the time stop, in bars. For an entry they are
  worked out from the entry's price (a priced order's price, or the last close for a market order: they move with
  the real fill). "None set": the model exits on its rules only. A close has none ("None: the order closes the
  position").
- **Context:** the market regime ([Market regime](learn:market-regime)), the volatility percentile
  ([Historical volatility](learn:historical-volatility)) and the headlines of the last closed bar ("unusual" when
  there are at least a few and several times the symbol's usual, [News](learn:news)), each the registered
  indicator's value there.
- **Size:**
  - **Capital (1/5):** the run's capital, the board's over its count;
  - **Units:** what that capital buys at the entry's price, by the model's
    [position size](learn:guide-strategies#position-size) (whole shares for a stock);
  - **Value:** units times that price;
  - **At risk:** units times the distance to the stop.
  
  The size is what the capital buys now, not what the run has compounded to since the symbol's first bar. "No size":
  the capital buys no unit, or a number the size needs is not known yet (the volatility forecast for a size by
  volatility, the VaR when a VaR cap is on, the stop for a size by risk). A close or a hold has "No new size: the
  order keeps or closes what is held".

  **Check against my limits** (an entry with a stop and a target): the same order sized under your limits of
  [Day trading](learn:guide-settings#day-trading) and its pre-trade check, PASS or BLOCK with each reason and its
  fix, as the Trade plan's [Check](learn:guide-indicators-and-analysis#check) (no Kelly and no
  evidence ladder: a model's ticket). On request only; the ticket's own numbers do not change.
- **Forecast:** the profile's forecast at the last closed bar ([Forecast probability](learn:forecast-probability)): its **Horizon** in bars
  (Position 5, Long-term 4, Swing 7, Day 12), the **Chance up** and the **Expected return**, a log return in percent.
  - **Expected value after costs** (among the key numbers):
    $$EV = s\,E + 100\,k\,\ln(1 - c)$$
    where $s$ is the side the recommendation leaves (1 long, −1 short, 0 flat), $E$ the expected return, $c$ a fill's
    cost as the engine prices a decision (the commission and the slippage, a fraction of the price; a recommendation
    pays the default commission and no slippage) and $k$ the fills still to pay: 2 for an entry and its exit, 3 for a
    reversal, 1 for a close or a held position's exit. A close leaves no position, so its number is the fill's cost
    alone: it is called **Fee to get out** (**Fee** in the list).
  - **Meta-label filter:** whether the [filter](#the-meta-label-filter) would take the trade or pass on it, its
    P(earn), its model and the model's events per parameter ("Take (P(earn) 61.00%, GAM, EPV 14.20); shown only"). An
    entry's at the last close, a held position's at the close before its entry; none for a close. "No filter: Not
    enough yet (12 of 50 events)" until the model has enough trades; "Its trades are being walked" while the filter's
    first walk runs (see the card under the recommendations). Only on recommendations read now: not on the scheduled
    run's (an account's, until you change a field or click **Refresh**) and not on a past day's (the filter's model
    learnt from trades closed after it).
  - **Correlation with its sector:** the stock's correlation with its sector ETF against its own range, from Sectors ›
    [Relations](learn:guide-research#relations)' last run (a break, below its range, inside, or no range yet);
    shown only, on recommendations read now.
- **Open the chart:** the symbol on the profile's decision interval, in the Chart view. **Open the model in
  Strategy:** the model in the Strategy tab, where you can backtest it.
- The foot names the model and the last day of the data it was chosen on.

### The evidence

What the leaderboard knew of the model on this symbol when it was saved. The first three are among the key numbers at the
top of the ticket, the rest under **Evidence**:

- **Deflated Sharpe** over **N trials:** the chance the out-of-sample Sharpe beats the best of all the configurations
  ever tried on the symbol ([The trial count and the Deflated Sharpe](learn:guide-strategies#the-trial-count-and-the-deflated-sharpe)).
- **Track record:** the out-of-sample record in years, and the record its Sharpe **needs** to stand above its
  trials' best at 95 % (the minimum track record length, MinTRL). "No length is enough": the Sharpe is not above it
  (a Deflated Sharpe of at most 0.5). "Its need not measured": a row saved before the measure existed.
- **Holdout, a year:** the model's net annual return on the holdout against buy-and-hold's over the same bars.
- **Forward record:** the symbol's closed trades in the profile's live account on this model: how many, how many
  won and their compounded net return ("3 trades closed in Position account, 2 won, +4.10% net"). "None yet: no live
  account on this model", or "No trade closed yet in …". A record, not yet evidence: the account's
  [Track record](#track-record) says when it is enough, and [Paper trading and forward testing](learn:paper-trading)
  what a forward record and a track record can and cannot show.
- A model saved before its evidence was kept shows "Saved before its evidence was kept": save it again from its
  leaderboard.

### Why

Under the recommendation, Claude can explain it in words: what the order and the exits are, what the forecast, the
context and the evidence say, and what speaks against it.

- **Explain:** asks Claude once, with [Settings › Claude](learn:guide-settings#claude)'s model and effort for
  **Why this ticket** (Claude Opus 5.5 at medium at first); the month's spend shows under it. The explanation of a final bar is kept with the
  recommendation (its model, symbol, bar and action), so the same recommendation shows it again without asking, with
  the numbers the card had when it was made (a held position's change since is not in it). **Explain** beside it asks
  again: with the same numbers it keeps the explanation (no call), with other numbers it is made again. A new bar or
  action is a new recommendation, with its own **Explain**. A provisional bar's explanation is not kept (the bar may
  still change). The line under it says the day it was made, the model and what the call cost.
- **Only the card's numbers.** Claude is sent the recommendation's facts as the card shows them, by name, and the
  forecast's calibration line under the recommendations; never the symbol, its name, a date, the holdout's return or
  the meta-label filter's line (its refit learnt from the holdout's trades too). Claude writes each number as the name
  of its fact, and ChartLab fills in the value as the card shows it: an answer with any other number, or a fact the
  card does not have, is sent back once and then refused. So the explanation holds no number the card did not show.
- **It changes nothing.** The recommendation, the account and the model are the same with or without it.
- **Claude off** (no `ANTHROPIC_API_KEY` in `.env`): one line, "Claude is off, so it cannot explain a recommendation",
  with a **How to turn it on** link to [Keys](learn:guide-getting-started#keys), in place of the button; everything
  else works. A refusal, an answer cut off, or one refused twice says so, and nothing is kept.
- Before any call, ChartLab checks what it is about to send: a key or the path of ChartLab's `.env` stops the call,
  and nothing is sent (every call to Claude); here and in Reviews, any `.env` path or a holdout field stops it too.

### Capital split

Below the recommendations, **Capital split** splits the capital over the recommendations that leave a position (an
entry or a position held), through the profile's [limits](#limits-and-the-kill-switch)
([Risk limits and the kill switch](learn:risk-limits) explains the weights and the limits):

- **Weights:** **Equal** (1/N each, N the board's count, as each recommendation is sized) or **Risk parity**: each
  symbol gets $\tau / (N\,\sigma)$ of the capital, with $\tau$ Settings › Agents' **Board target volatility** (10 % a
  year at first) and $\sigma$ the symbol's
  volatility forecast a year at the last close, so a calm symbol gets more than a wild one. "no forecast": the symbol
  has too few bars for one.
- **The table:** each symbol's weight asked (% of the capital), the dollars after the limits, the units at those
  dollars (an entry's; "—" for a position held), and **Cut by**: every limit that cut it (the per-symbol limit, the
  positions limit, the exposure limit). The per-symbol limit and then the exposure can both cut one.
- **Cash left:** what no recommendation takes.

Under the recommendations, **Forecast calibration** checks the forecast behind each recommendation's **Chance up**:
its P(up) at each decision bar of the model's symbols against whether the close a horizon on was higher, since the
profile's live account started (the headline) and before it. It gives the Brier score against always forecasting the
base rate (a calibrated forecast scores lower), from 100 independent outcomes (horizons that do not overlap); below
that, "Not enough yet (12 of 100 independent outcomes)".

### The meta-label filter

Last under the recommendations, **Meta-label filter** asks a second question of the model's trades: will this one earn
after costs? A second model learns it from the model's own record (its out-of-sample walk, then its holdout) and
passes on the trades it expects not to. It is **shown only**: no recommendation, account or agent changes with it.
[Meta-labeling](learn:meta-labeling) explains the method and its statistics.

- **What it reads**, at the close before each trade's entry (no later bar): the market regime (the variance ratio's
  z), the volatility percentile, the forecast's P(up), the headlines' count, the order-flow imbalance and the quoted
  spread (the median of the last day sampled before). An unknown value is 0 with a flag beside it; a feature known on
  under 30 % of the trades is left out.
- **The label:** the trade's net return after costs, as the engine priced it, above 0. Trades that overlap in time
  weigh less (their average uniqueness).
- **The model,** by a fixed rule (its hash is under the curve), refitted at each window of the walk on the trades
  closed before it, less an embargo of the profile's horizon: no filter under 50 trades of the smaller class (won or
  lost); a Bayesian logistic regression on the features' ranks under 10 events per parameter (EPV); a logistic GAM
  (a smooth curve each feature, its smoothness learnt from the data) from 10. It moves to the GAM at 12 and back under
  8, so it does not flip at the line.
- **It takes a trade** when $p\,W - (1 - p)\,L > 0$: $p$ its P(earn), $W$ and $L$ the average win and loss of the
  trades it learnt from.
- **The verdict:** the trades it took against 1,000 random filters that take as many in each window (seed 0): "An
  edge" when fewer than 5 % of them do as well, else "No edge found". From 20 trades taken by a fitted filter; below,
  "Not enough yet".
- **The table:** each side's Sharpe a year, its Deflated Sharpe (the filter's configurations count as trials, with
  the leaderboard's), the hit rate, the average win and loss, and the trades taken and passed on. A statistic under
  its threshold has no row: a line under the table names it and says what it has of what it needs ("Sharpe, a year:
  not enough yet (30 of 60 daily returns)"). With nothing over its threshold there is no table, only the lines.
- **The curve:** a growth of 100 with the filter (a trade passed on is flat over its bars) against without
  (**Scale:** **Auto**, **Linear** or **Log**).
- **Refits:** each window's model, the trades it learnt from (earned or not), the features left out and the window's
  trades it took; the last row is the model the recommendations read. Windows with too few trades for a model are one
  line: how many of them, and why the newest has none.
- **The curves:** the recommendations' model, a feature each: its term in the log-odds over the feature's values, ± 2
  posterior deviations shaded. Above the dashed zero, the value raises P(earn). A linear model adds its slope.
- **P(earn) against whether the trade earned:** its reliability diagram and Brier score, as the forecast's.
- **The newest trades:** a log of each trade with its P(earn) and whether the filter took it.

It is walked once a model, in the background (a minute or two), and kept.

![The meta-label filter of a Long-term model on the test data: too few trades for a model yet, so one line says why no refit has one, and the filter takes every trade](img/agents-filter.png)

## Ranking

![Agents › Ranking on the test data: four stocks, under the 30 a day the test needs, so no feature is tested and the board stays empty](img/agents-ranking.png)

The ranking across stocks (QB8): which of four features has ranked the stocks' next returns, honestly tested, and the
trading universe's candidates they rank today, each with calibrated odds, a size and a check against your limits.
**Shown only:** the tab changes no ticket and no paper account, and sends nothing anywhere. A candidate is a stock to
study, not an order.

- **Recompute:** runs it again now, in the background with its progress, time left and **Cancel**; it also runs by
  itself after each close (once most stocks' bars have the session) and when Settings › [Quant](learn:guide-settings#quant)
  or Day trading changes. "Computed 3 h ago on the bars to …" says how old the stored run is; the tab reads it
  at once. Before the first run the page says it is not computed yet, with **Recompute** under the line. A run
  whose panel would pass Settings › Storage's memory limit is refused with the sizes.
- **Stocks** and **Past members:** the stocks with daily bars, the S&P 500's members on the last day, and how many
  past members are left out (bars not their own, or none yet: load them in Sectors ›
  [Universe](learn:guide-research#universe)). A member counts only on its days in the index (point in time); a
  trading-universe stock outside the index counts on every day, which flatters the past (survivorship).
- **The gate:** the four features (the s-score against SPY and the sector's ETF, the 12-1 momentum, the 52-week
  high's nearness and the 60-day beta against SPY), each in a direction set before the data (a low s-score, a high
  momentum, near the 52-week high and a low beta rank higher), make one composite. **Composite tests** gives its mean
  daily **Rank-IC** at each horizon (Spearman over the day's stocks, on days with at least **IC needs at least** of
  them), its **NW t** (Newey-West), its one-sided **p** and its **q** (Benjamini-Hochberg, or Benjamini-Yekutieli,
  over the composite's own horizons), the **Days** and **Stocks a day**, **Spread, gross** (the top quantile's mean
  return less the bottom's, in the direction set in advance), **Spread, net** (the same less both legs' round trips:
  each stock pays its measured spread, or **Cost a side** when it has none), and the top tranches' **Sharpe** net of costs (a trial). **Passes** at the board's horizon: the
  composite ranks the stocks; **Fails**, or not tested: the board stays empty and says so. A horizon that could not be
  tested has no row: one line says how many were not and what is missing ("Not tested: a day needs 30 stocks, and 4
  have bars"), and with none tested it stands in place of the table.
- **Each feature alone:** the same columns for each feature at each horizon (two-sided p, q over all sixteen), as
  information: a feature alone does not gate the board, and its line says how it did and whether its IC runs
  against its set direction.
- **The regime as sources:** the curve (TLT/IEF), credit (HYG/LQD), dollar (UUP) and concentration (RSP/SPY) trends
  join each candidate's DT11 stack only when they beat the constant out of sample after the false discovery rate;
  elsewhere their weight is 0. The line counts the candidates that kept each. They are chosen on the earlier half of
  the out-of-sample rows, and **Beats** / **Does not beat** is judged on the later half only, so fewer candidates
  show a verdict than before.
- **The board:** the composite ranks the trading universe's stocks; the top ones get DT11's
  calibrated **P(target first)** of a long plan at the last close (the note under the title says so: the IC tests
  and the forward record enter at the next close), the stop and target **Stop** and **Target** σ√h
  away, with its 95% range, and the **E[R] net** of costs with the same range. The board keeps the best E[R] whose
  correlation with every candidate above it stays under **Most correlation** (Ledoit-Wolf), at most **Board size**;
  the others are listed with why. **Size** is DT4's on Settings › Day trading's account and today's entries (a
  model's ticket: no Kelly, no ladder), and **My limits** DT5's **PASS** or **BLOCK** without the rules only a fresh
  price inside the entry window can settle: recheck before taking one. **Details** (the **Why** column) shows the
  odds' evidence, each reason and fix, and every source's status.
- **The forward record:** each night's board is kept; once its horizon has closed, its candidates' mean return net
  of the cost stored with that board beside the trading stocks' mean (gross).
- **Download CSV** above the board and above the forward record saves each as a [CSV
  file](learn:guide-chart#csv-files).

More in [Cross-sectional ranking](learn:cross-sectional-ranking).

## Accounts

![A Long-term account on the test data, started in 2005 on three synthetic symbols that fall for years and end in 2018 (so its **Today** spans the years since), under the Long-term limits: its shekels, the profit split between the trading and the dollar, its curve against buy-and-hold, and its Risk card](img/agents-account.png)

A **live paper account** runs one profile's saved model on the real clock, from an amount of shekels, and shows over
time what it made or lost. There is at most one live account a profile, and any number of
[portfolios](#starting-a-portfolio), each named.

- **Update now:** runs at once every account, and every profile's recommendations, that has a closed bar to decide, as
  the automatic run does; the status line beside it says how many ran ("Nothing new has closed" when none). While a
  backend runs (ChartLab open, or the hidden one of [Running the live accounts](#running-the-live-accounts)), it does
  this by itself every 30 seconds.
- **The four profile cards** (**Day**, **Swing**, **Position**, **Long-term**): "No account", or the live account's
  shekels and its profit since the start (or "Flat until its first session"; "Paused" or "Stopped" when so), and
  **Formula changed** when so (below). Click one to show that profile below.
- **The Portfolio card:** "No portfolio", or how many portfolios run. Click it to show them below: with more than one,
  **Portfolios** lists them to choose one; **Start a portfolio** opens [Starting a portfolio](#starting-a-portfolio).
- **Start an account:** "No … account yet" and this button, when the profile has none: it opens
  [Starting an account](#starting-an-account). When no model of the profile beats buy-and-hold or cuts risk, it is
  disabled, with its reason under it and as its tooltip ("No … model beats buy-and-hold or cuts risk: save one from
  its leaderboard."). With no
  portfolio yet, the Portfolio card says so the same way, with **Start a portfolio**.
- **The account:** its name, its status (Live, Paused, Stopped, Retired), its model (a portfolio's models and how
  they are weighted: equal weights, fixed weights or risk parity), its first session, its shekels at the rate of the
  start, and its symbols; its models' [robustness](learn:guide-strategies#the-robustness-check) (**Robustness: passed …
  of … tests**; click it for the six); then the figures of [Profit and loss in shekels](#profit-and-loss-in-shekels), its curve
  against buy-and-hold (**Scale:** **Auto**, **Linear** or **Log**) with its models' expectation band drawn on it
  ([Track record](#track-record)), its **Risk** card ([Limits and the kill switch](#limits-and-the-kill-switch)), its
  **Factor exposure** (its equity in dollars on the market and five long-only tilts, [learn
  page](learn:factor-exposure)), and six
  tabs:
  - **Positions:** each symbol held, its side, units, entry and price now, and the profit in shekels;
  - **Orders waiting:** the orders decided at a close and not filled yet;
  - **Closed trades:** entry and exit, the return and the reason, newest first (here and in the two tables above, a
    symbol charts it, and a right-click opens [its menu](learn:guide-chart#the-symbol-menu));
  - **Journal:** see [The journal and notifications](#the-journal-and-notifications);
  - **Reconciliation:** see [Reconciliation](#reconciliation);
  - **Track record:** see [Track record](#track-record).

  **Download CSV** on **Closed trades** saves every trade (the open ones too, marked) and on **Journal** every row
  the agent wrote, as a [CSV file](learn:guide-chart#csv-files).
- **Formula changed:** an update of ChartLab changed the formula of an indicator the account reads, or the backtest
  engine. The account goes on. Under its name a line says what changed (its version before → after) and when: its curve
  and trades are computed with the new version from its start, and its journal keeps what was decided before, so the two
  can differ. Where they do, the line counts the journal's rows that the new version does not decide, and those it
  decides that the journal did not have. The mark stays, and no note is made. For a record of one formula only,
  start a new account (**Reset**; a trend portfolio: **Retire**, then start it again).
- **Earlier <profile> accounts** (the Portfolio card's: **Earlier portfolios**): the profile's retired accounts
  (or portfolios), each with its
  model (a portfolio's name), its first session and its profit. Click one to show it (its positions are sold, its
  trades all closed).
- During a session the account is marked at the newest minute's price: "a session is open, the positions marked at
  its newest price". These marks, and a market order shown filled at the session's first minute's open, are
  **provisional**: the account's own numbers come from the engine's next run, at the next close.

### Starting an account

![Start an account: the side, the model and the amount in shekels](img/agents-start.png)

1. Save a model of the profile from its [leaderboard](learn:guide-strategies#the-leaderboard). Only a model that
   does [what it is for](learn:guide-strategies#the-leaderboard) can run an account; one saved "(does not beat
   buy-and-hold)" or "(does not cut risk)" is listed but cannot be chosen. A model that ends with "· cuts risk" says
   beside its account that it is not expected to beat holding.
2. In **Accounts**, choose the profile's card and **Start an account** (or, after **Save** on the leaderboard, its
   **Start an account**, which opens the panel on that model). The panel **Start the … account**:
   - **Side:** **Long only**, **Short only** or **Long and short**: the side the model's rules trade (at first, the
     side of the newest model that may run an account);
   - **Model:** the profile's saved models of that side, newest first;
   - **The robustness warning,** when the model's [robustness check](learn:guide-strategies#the-robustness-check) was
     never run or failed a test: it says which, and **I have seen this** has to be ticked before the start. It blocks
     nothing, and another model's warning is ticked again;
   - **Amount ₪** (Settings › Agents' **Account capital**, 100,000 at first);
   - **Limits:** the profile's in Settings › Agents (see [Limits and the kill switch](#limits-and-the-kill-switch)),
     each on or off;
   - **Pause it when its record falls below its expected band:** [the stop rule](#the-stop-rule), on at first. It is
     chosen here, before the account has a record: later it can be added, never removed;
   - **Save as my default** writes the amount and the limits to [Settings › Agents](learn:guide-settings#agents);
     **Reset to app default** puts the app's back.
3. **Start the account** (or **Cancel**, **Close**, `Esc` or **Back**). When no model of the chosen side may run one, or the
   profile already has a live account, the button is disabled, with its reason under it and as its tooltip. While an account
   trades a model, the model cannot be deleted or given other rules.

The account starts **flat** at the next session that has not opened yet, and its first entry is a new signal of the
model, not a position the model already held. It trades every symbol of the model at an equal share, with the costs and
the rate on idle cash of the leaderboard run its model was saved from: the ones its band is made of. A model saved before
that interest existed keeps earning none. The
shekels become dollars once, at the Bank of Israel's representative rate of the last day before the start; the rate shows under the
account's name, and its day in the **₪ per $** tooltip.

### Starting a portfolio

A **portfolio** runs several saved models, of any profiles, on one amount of shekels, beside the profiles' accounts.
In **Accounts**, choose the **Portfolio** card and **Start a portfolio**. The panel:

- **Name:** each running portfolio has its own (a second one of the same name is refused while the first runs).
- **Models:** every profile's saved models; check the ones it runs, each once (one that does not do what it is for
  cannot be checked). It trades every symbol of each, a symbol of two models twice (once a model). A model whose
  robustness was not checked, or failed a test, brings the warning of [an account](#starting-an-account), with **I have
  seen this**.
- **Weights:** how the capital splits:
  - **Equal: a share each:** every symbol of every model the same share;
  - **Fixed: a weight a model:** a **Weight of … %** for each model (an equal share at first), split equally over its
    symbols; the weights add up to 100 % at most, the rest is cash;
  - **Risk parity: by volatility:** each symbol $\tau / (n\,\sigma)$ of the equity at its entry, $n$ the number of
    symbols, $\sigma$ its volatility forecast a year and $\tau$ the **Target volatility %** (Settings › Agents'
    **Portfolio target volatility**, 10 at first).
  - **Equal risk (ERC): each adds the same risk:** the weights at which every symbol adds the same share of the
    portfolio's variance;
  - **Hierarchical (HRP): by clusters of correlation:** the symbols grouped by how they move together, and the money
    split between the groups by their variance. ERC and HRP read the covariance of the symbols' last 252 daily returns
    (Ledoit-Wolf) up to the close before each entry's day, add up to the whole equity and buy nothing before 60 common
    days; more in [Portfolio optimization](learn:portfolio-optimization);
  - **Capped minimum variance: long-only, 25% at most each:** the least variance on the same covariance with no
    short and each symbol at most 25% of the equity (more when there are fewer than four symbols: 1/N); a fixed
    cap, not Settings › Quant's, so a saved account's numbers never move. More in [Constrained
    portfolios](learn:constrained-portfolios).
- **Limits:** the strictest of its models' profiles' in Settings › Agents (each limit's smallest), each on or off.
- **Pause it when its record falls below its expected band:** [the stop rule](#the-stop-rule), on at first.
- **Amount ₪** (Settings › Agents' **Account capital**); **Save as my default** writes the amount and the target
  volatility there, **Reset to app default** puts the app's back; then **Start the portfolio** (or **Cancel**, **Close**, `Esc` or **Back**).

It starts flat at the next session and decides on the bars of each model's profile, at the quickest profile's
cursor, with the costs and the rate on idle cash of its costliest model's run.

### A trend portfolio

![A trend portfolio's paper account: what it holds, what the next open buys and sells, and when it decides
again](img/agents-trend.png)

A **trend portfolio** is one account over many assets, run by a row of the Leaderboard's
[Portfolio board](learn:guide-strategies#the-portfolio-board) (**Fixed**, **Search** or **Average**), exactly as the
board's last run left that row. It is opened on the board: in a row's detail, **Open a paper account**. Any row can
have one, several can run at once, and they show in **Accounts** under the **Portfolio** card.

- **Name** and **Amount ₪:** as in the other panels.
- **Pause it when its record falls below its expected band:** [the stop rule](#the-stop-rule), on at first.
- **The warning:** a row that did not do its role out of sample, or on the holdout, or whose
  [robustness](learn:guide-strategies#the-robustness-check) was not checked or failed a test, says so, and **I have
  seen this** has to be ticked. What the row lacked stays written beside the account.
- **Open the account** (or **Cancel**) starts it at the next session: it buys its shares at that open.

It trades only at its own rhythm (each month, for **Fixed**). At the close that decides, it reads the trend of each
asset, and the next open buys and sells the difference. Units may be parts of one. It has no limits, and no **Reset**:
a new one is opened from its row.

- **Assets** (in place of **Positions**): each asset's **Next open** (what to buy or sell, about, after a deciding
  close; "—" otherwise), its **Share now** and **Share decided**, its units and its last close, and the day of the
  next rebalance. Before its first session it says that nothing is held yet.
- **Journal:** a `buy` or a `sell` for every asset a rebalance moves, at the close that decided it, and its fill at
  the next open.
- **Track record:** as [every account's](#track-record); its band is drawn from its row's own daily returns.
- Paused, its rebalances only sell; resumed, it buys again from its next rebalance.
- **An asset that stops trading** (no bar for more than ten days while the others trade) is named above the table. It stays
  at its last price, the next rebalance sells it at that price, and the account goes on with the others. A note says so.

### Limits and the kill switch

An account's limits act on the money each entry is given; with every limit off, each entry gets its share with no
cap. A limit off is no limit. [Risk limits and the kill switch](learn:risk-limits) explains why each limit is there
and what it costs. Each new account starts on its profile's:

| Profile | Exposure | Per symbol | Positions | Daily loss | Kill switch |
|---|---|---|---|---|---|
| Day | 100 % | 25 % | 8 | 2 % | 10 % |
| Swing | 100 % | 25 % | 10 | 3 % | 15 % |
| Position | 100 % | 25 % | 12 | off | 20 % |
| Long-term | 100 % | 30 % | 12 | off | 25 % |

- **Exposure %:** the most of the equity in the market at once. Entries of one bar that ask for more than the room
  left share it in proportion. Off, the cash goes to the first to ask, as with no limits.
- **Per symbol %:** the most of the equity in one symbol (its entries of two models together). An entry that would
  go over is **trimmed** to the room left.
- **Positions:** the most symbols held at once; a new symbol beyond it is **blocked** (the first to ask enter first).
- **Daily loss %:** down this much since the last session's close: no new entry until the next session (the exits go
  on). A **stop** row in the journal, and a note.
- **Kill switch %:** down this much from its peak (in dollars, the trading alone), at a close of a final bar (a
  provisional bar may still change): everything is sold at the next open and the account stops for good, its status
  **Stopped**. A **kill** row in the journal, and a note. A stopped
  account cannot be paused or resumed: **Reset** starts a new one.
- **Risk** (the card above the tabs): the exposure now against its limit, the largest symbol's share, the positions,
  today's change and the fall from the peak against the stop and the kill switch, and how many entries the limits
  blocked or trimmed (by limit) and how many daily stops there were.

In the start panels, each limit is a checkbox (**Exposure limit**, **Per symbol limit**, **Positions limit**,
**Daily loss limit**, **Kill switch limit**) and, when on, its field; turned on, a limit the profile has off starts at
a value of its own (3 % for a daily loss, for example).

### Profit and loss in shekels

The account trades in dollars and is counted in shekels. With $C$ the shekels at the start, $X_0$ the rate then,
$E_0 = C / X_0$ the dollars, $E_t$ the dollars at moment $t$ and $X_t$ the Bank of Israel's rate of $t$'s day (the
last one before when it has none):

$$E_t X_t - E_0 X_0 = \underbrace{(E_t - E_0)\,X_t}_{\text{Trading}} + \underbrace{E_0\,(X_t - X_0)}_{\text{The dollar}}$$

- **Equity:** the shekels now, $E_t X_t$ (with the session's provisional marks during a session).
- **Since start:** the profit in shekels and as a percent of the amount at the start.
- **Today:** the shekels since the last session's close.
- **Trading:** what the trades made, at today's rate.
- **The dollar:** what the dollar's move against the shekel made on the dollars converted at the start. The two add
  up to **Since start** (without the provisional marks).
- **₪ per $:** the rate used now; its tooltip names its day and the rate at the start.
- **The curve:** the account in shekels at each closed bar, against the same shekels put into the model's symbols at
  equal shares on its first session and held, both at each day's rate. Hover it for the values.

The rate is the Bank of Israel's daily representative rate (the [USD/ILS official rate](learn:guide-markets#israel) of Markets), so a day's
rate moves the whole account in shekels, positions and cash alike.

### Pause, resume, retire and reset

- **Pause:** no new entry from now; the exits (stop, target, trailing stop, the exit signal) go on, and an entry
  order still resting is cancelled at the next close. An entry signal against the position held closes it instead
  of reversing it.
- **Resume:** entries again from the next close (a trend portfolio: from its next rebalance).
- **Retire** asks for the account's end **in your words** (**Why, in your words**): without a reason **Retire the
  account** stays disabled. The account is sold at this moment and stops for good. It moves to **Earlier <profile>
  accounts** (a portfolio: **Earlier portfolios**), with its journal and its reason, and its rule goes into the
  [failure log](#the-failure-log).
- **Reset** (**Retire and start anew**, with a reason too): retires the account and opens **Start an account** (a
  portfolio's: **Start a portfolio**) for a new one. There is no reset in place: the old account stays in the history.
- A **Stopped** account (its kill switch) has **Retire** and **Reset** only.

Each of these is a row of the journal.

### The stop rule

The stop rule says before the account starts what will end its buying: its record falling **below the band** its
model's own past expects ([Track record](#track-record)). Decided in advance, it is not argued with later.

- It is checked once a day, at the session's end, **from 60 sessions on**. Before that a healthy account falls below
  its band by luck too often. When it was measured, checking from the first day paused about 13 healthy accounts of
  100 in a year; from 60 sessions on, about 3.
- When it fires, the account is **paused**, as **Pause** does: what it had decided at that close still fills at the next
  open, and from then on it only sells. A note says so ("…: paused by its stop
  rule"), and so does the account. **Resume** it or **Retire** it. Resumed, the rule does not pause it again until its
  record has been back inside the band.
- The line under the account's figures says since when it has the rule and how many of the 60 sessions it has.
- **Add the stop rule** (an account that has none): a question, then the rule holds from today, with the day in the
  journal. A rule that is set cannot be removed.

### The journal and notifications

- **Journal:** every event in the order it was written, newest first: `start` (the hash of the model as it was
  frozen), `order` (a decision at a bar's close: open, close, reverse, cancel, expire), `fill`, `run` (a run's
  cursor), `pause` (by you, or by the stop rule), `resume`, `retire`, `rule` (the stop rule added to a running
  account), `block` (an entry a limit cut, **blocked** or **trimmed**, beside its fill; or a daily loss **stop**), `kill` (the kill switch) and `version` (an indicator the
  account reads, or the backtest engine, changed since the run before: its id, its version before → after). Each row names the bar it is about, the symbol, its
  strategy (the **Setup** column: the trade's setup tag, read only), the action, the units, the price and when it
  was **written**.
- **late:** a decision written after the open it was meant for (by more than two minutes): no backend ran when its
  bar closed (see [Running the live accounts](#running-the-live-accounts)), so the account decided on it later, at
  the price it would have had. The journal keeps it as
  written. A decision about the past that a new formula or a rescaled history gives is marked **late** too.
- Nothing in the journal is changed or deleted while the account exists. The model is frozen at the start: a model
  saved again later does not change a running account. An update of ChartLab that changes an indicator's formula does,
  and says so (**Formula changed**, above).
- **Notifications:** each run that places orders or fills makes a note ("Position account: 2 orders"), and so does a
  change of a profile's five recommendations (a symbol in or out, an action changed), and so do a daily loss stop ("…:
  daily loss stop") and the kill switch ("…: kill switch"). The app shows the newest as a message, and as a browser
  notification while the window is hidden, once **Allow browser notifications** has been granted (in the
  [Alerts](learn:guide-chart#alerts) tab). Decisions taken late make one note for all the accounts, "While ChartLab
  was closed". Notes made while the page was closed show when it opens.

### Reconciliation

The **Reconciliation** tab compares the journal, written on the bars as they were then, with the same model run again
on the final bars, and the fills with what the market offered. It is in every account and in a forward paper agent
(a replay reads final bars only). Its label says how many differences have no reason: "Reconciliation
(2 unexplained)". [Backtest vs live](learn:backtest-vs-live) explains each reason with a small example, and what can
and cannot be done about it.

- **When:** an account's, once a day, 16 minutes after a session closes, while a backend runs (a retired account's
  once more, to its end); a forward paper agent's only on **Reconcile now**, which runs either at once. Nothing is
  written to the journal: the report is kept beside it, and the next one replaces it.
- **The summary line:** the bar it reaches, when it was made, and how many decisions are the same, how many differ
  (with a cause of their own, following one) and how many are unexplained.
- **Differences:** each decision that is **Changed** (another price, units or kind), **Journal only**, **Final only**
  or **Late**, with its bar, its symbol, the journal's and the final run's decision, and one **Reason**, the first
  that fits: a **Corporate action** (the bars read were the final ones times one factor), a **Trading halt**, a
  **Missing bar**, a **Provisional bar revised** (a bar read before it was final changed), a **Late decision**. A
  difference with no evidence of its own that comes after one in its symbol (or, when only its units or price
  moved, in the account) **follows** it and takes its reason ("follows #1"). Any other is **Unexplained**: never
  guessed. The **Evidence** column says when it was decided before an update changed the engine or an indicator of
  the account ("Decided before a formula changed: engine 1 → 2"), which may be why, or before accounts recorded
  those versions (January 2027).
- **Fill realism:** each fill of the final run against the SIP quote that would have filled it (the ask for a buy,
  the bid for a sale) one second after the bar's open, one second before its close, or the second the tape reached
  a stop or a limit; the **Shortfall** in bps (positive when the market was worse than the engine), and at a
  session's open or close the official **Auction** price and the shortfall against it.
- **Limit orders on the tape:** each limit order, filled or not, over the bars it waited: **Traded through** (volume
  beyond the limit), **Touched only**, **Not reached**, or **Not checked** (more than 20 pages of trades in a bar).
- **Costs:** for each kind of fill (at the open, the close, a stop, a limit) the slippage the profile assumes and
  the one measured (mean and median), and the auction's shortfall. From 20 fills at the open, the close or a stop
  with a quote, a **Proposed** slippage: it changes nothing until you edit the profile's costs yourself.
- Without the [Alpaca keys](learn:guide-data#the-sources) the comparison still runs, and the tab says "No SIP
  access": the fills and the limit orders are not checked against the market.

### Track record

The **Track record** tab asks whether the record so far is what the model's evidence expected, or whether its edge is
gone. It is in every account and in a forward paper agent (a replay is a backtest: its band is its own record). Its
label says when the record is below the band: "Track record (below the band)". Each figure says what it needs; below
that it shows "Not enough yet (12 of 60 daily returns)", never a number.
[Paper trading and forward testing](learn:paper-trading) explains the band, the forward Deflated Sharpe and the
minimum track record length.

- **The band** (also on the curve above the tabs): the record's models' own daily returns, out of sample and on
  the holdout (each symbol at an equal share, the models at the account's weights), drawn again 1,000 times in
  blocks of about a month (a stationary block bootstrap), as many sessions as the account has run. The shaded area
  holds 90 % of those paths at each session (5 % to 95 %), the dotted line is their median, and the line under it is
  the **simultaneous lower band**: 95 % of the paths never cross it at any session. The record is **below** the band
  when its last final session (16 minutes after the close) is under that line, **above** when over the 95 % point,
  else **inside**. A model saved before the band existed is walked forward again once in the background ("being
  walked again, once"); one its leaderboard run no longer matches is walked on its profile's default choices, and
  the tab says so.
- **Forward Sharpe, a year**, and its **Deflated Sharpe** with one trial (the chance its true Sharpe is above 0),
  from 60 daily returns; **Against buy-and-hold** the same on the returns less buy-and-hold's.
- **Track record:** the models' out-of-sample Sharpe, the months its record needs to tell that Sharpe from luck at
  95 % (the minimum track record length) and about how many more months that is; from 60 returns, the months the
  record's own Sharpe needs.
- **Closed trades:** the share won and the average win and loss, from 20 trades.
- **Rolling Sharpe, 63 sessions:** the record's Sharpe over each quarter, against the models' out-of-sample one
  (the dashed line): an edge that fades slopes down.
- **Forecast calibration since its start** and **before its start:** as under the recommendations
  ([Capital split](#capital-split)), on the account's symbols, with the reliability diagram
  (a bin of fewer than 10 forecasts is not drawn).
- **You and the model:** your [practice sessions](learn:guide-strategies#replay-and-practice) on its symbols at its profile's
  interval, from 5: how many beat buy-and-hold and the strategy, the median annual excess over buy-and-hold, a sign
  test, and the record's own excess.
- **Compare with:** another account or forward paper agent, over the sessions both have: each one's return and
  Sharpe, and the chance this one is the better (the Deflated Sharpe of the difference), from 60 common sessions.
- **From 60 sessions on:** a shorter record is not judged against the band. The tab says how many sessions it has.
- **The note** (an account's; a forward paper agent's band is read in its tab only): once a day, after the final
  bars, the backend checks the band: a note when the record goes below it
  ("Position account: below its band") and one when it leaves it ("…: back in its band", or "…: above its band"),
  once each.

### When the accounts decide

- **Day** and **Swing** decide on a bar as soon as it closes, on the newest bars (a provisional bar too): their next
  bar opens at once.
- **Position** and **Long-term** wait 16 minutes after the close for the final daily or weekly bar (the SIP's
  bars are 15 minutes late): their next open is the next session's.
- The accounts decide only while a backend runs (ChartLab open, or the hidden one below). When none ran, the next
  run decides every bar closed meanwhile, in order, and marks a decision written after the open it was for **late**.

### Running the live accounts

An account decides only while a backend runs on your computer. These steps keep one running in market hours on
Windows, whether ChartLab is open or not.

**1. The Alpaca keys** (recommended). With them, the accounts read the SIP's bars and the
[Reconciliation](#reconciliation) checks each fill against the market's quotes; without them, they run on Yahoo's
bars and the tab says "No SIP access". Paste the two keys, then put Alpaca first in `.env`'s provider list
(`DATA_PROVIDERS=alpaca,yahoo,tiingo`, [Keys](learn:guide-getting-started#keys)) and restart ChartLab:

```powershell
cd $HOME\chartlab
.\scripts\alpaca-keys.ps1   # paste each key after its =, save, close Notepad
.\scripts\alpaca-keys.ps1   # again: both should say "set" (close Notepad again)
```

**2. Start the accounts.** Open ChartLab, then in **Accounts** choose a profile's card and **Start an account**
([Starting an account](#starting-an-account)), or the **Portfolio** card and **Start a portfolio**. Each starts flat
at the next session that has not opened.

**3. Install the scheduled task**, once:

```powershell
cd $HOME\chartlab
.\scripts\install-agents.ps1
```

- It creates the task **ChartLab agents** (running it again replaces it): Monday to Friday from
  [Settings › Agents](learn:guide-settings#agents)' **Background from** for its **Background hours** (15:00 for 9
  hours at first, to midnight), every 15 minutes, it runs `scripts\agents-background.ps1`. Those are your computer's hours; in Israel
  they hold the New York session (16:30 to 23:00, or 15:30 to 22:00 in the weeks the two summer times differ) and
  the 16 minutes after the close in which Position and Long-term decide and the reconciliation runs.
- In another time zone, set those two in Settings and run the script again: the window starts before 09:30 New York
  in every season and lasts to after 16:20 New York. `-At` and `-Hours` still override them for one install, for
  example `.\scripts\install-agents.ps1 -At 14:00 -Hours 10`.
- The task runs while you are signed in to Windows (a locked screen is fine). It does not wake a sleeping computer:
  a start it missed runs as soon as the computer is on again. It also runs on battery.

**4. What runs.** Each start of the task watches every minute until the window ends. When no backend answers on port
8000 and ChartLab is not open, it starts a hidden one; at the window's end it stops the one it started. A start
while the last one still watches does nothing. The hidden backend serves the page too: http://localhost:5173 opens
ChartLab while it runs, with no window.

**5. While ChartLab is open.** Opening ChartLab (the desktop shortcut, or `.\scripts\dev.ps1`) stops the hidden
backend and starts its own: the accounts go on deciding in it, in the task's hours or not. Once you close its window,
the hidden one is back within a minute, while the window lasts. Either is the same backend: it makes the
recommendations, the reconciliation, the band's notes and the daily backup.

**6. Check that it ran.**

- In ChartLab, the account's **Journal**: a `run` row for each run, with when it was **Written**; a decision marked
  **late** was written after the open it was for. **Update now** says "Nothing new has closed" when every account is
  up to date.
- The notes made while the page was closed show when it opens; "While ChartLab was closed" counts the late
  decisions.
- The task's last and next run, and the hidden backend's log: `data\agents-background.log` (its requests) and
  `data\agents-background.log.err` (its messages: an account that did not run, and why). Each hidden start writes
  them anew.

```powershell
cd $HOME\chartlab
Get-ScheduledTaskInfo -TaskName 'ChartLab agents' | Select-Object LastRunTime, NextRunTime
Get-Content data\agents-background.log.err -Tail 30
```

**7. Backups.** The backend backs up `app.db`, which holds the accounts and their journals, once a day while it runs,
the hidden one too ([Backups](learn:guide-data#backups)). `.\scripts\backup.ps1` makes one now. To put one back,
close ChartLab and run the restore. Until it ends (or its window is closed) the task starts no hidden backend, and the
desktop icon says a backup is being put back instead of opening:

```powershell
cd $HOME\chartlab
.\scripts\backup.ps1               # a backup now
.\scripts\restore.ps1              # pick a number, then y
```

**8. When the computer was off or asleep.** Nothing decides while no backend runs. The first run after (the task's
next start, or ChartLab opened) decides every bar closed meanwhile, in order, at the prices the bars give, and marks
those written after the open they were for **late**; a kill switch or a daily loss stop crossed meanwhile takes
effect at its own bar. The [Reconciliation](#reconciliation) lists them as **Late** ("Late decision"). A
Position or Long-term decision written before the next open is not late, so a computer off overnight costs nothing.
To avoid late decisions of Day and Swing, keep the computer awake in the task's hours.

**9. Updating.** Update through the desktop shortcut: it stops the hidden backend, updates, and runs the new
version; once you close it, the hidden backend comes back on the new version. `.\scripts\update.ps1` run by hand
does not restart a hidden backend that runs: it keeps the old version until the window ends. The task needs no
reinstall after an update.

**10. Stopping.** `.\scripts\install-agents.ps1 -Remove` deletes the task and stops the hidden backend. The accounts
stay as they are and decide again whenever a backend runs.

## Research agent

The research agent (NT7): it searches a closed space of conditions on a set, tests the best of them on the newest
bars the search never saw, and proposes the few that survive, each with the evidence for and against. It runs as a
background job in a process of its own, so the chart and the alerts carry on while it works. Paper research only: a
proposal is a condition to watch, never an order.

![Agents › Research agent: a run on the test data and its proposals](img/agents-research.png)

- **Set:** the trading universe (the default), the research universe (its members point in time), **Symbols** (one
  or several typed) or a watchlist, on daily bars. **Side:** long or short. **Horizon** (bars) and **Candidates** (50
  to 10,000) start at Settings › Quant's [Research agent](learn:guide-settings#quant).
- **Templates:** the space it draws from: **An output against a level** (RSI under 30), **An output against an
  output** (a fast EMA over a slow one), **A cross**, **A z-score** (of the close or of RSI over a window), **Rising
  or falling**, and **The time (weekday, month)** as a filter. Each candidate joins up to three of them, on a coarse
  grid of parameters from the indicator registry. With fewer candidates than conditions, the single conditions are
  drawn from every template in turn. **QB8's features** adds the ranking's features (momentum, value
  against the market, volatility) as conditions.
- **Goal for Claude (optional):** a goal in words narrows the space to the templates and indicator families Claude
  picks for it, among the templates checked. Claude reads the goal only, never a symbol, a date or a bar. Without
  Claude's key a goal is refused; leave it empty for the plain space.
- **Run the agent:** a background job with its progress and **Cancel**. A symbol that fails is a note in **The run**,
  not a stop. Every candidate is one trial in the registry, counted on this set, side and horizon for good.
- **How it tests:** the newest share of the bars (Settings › Quant's **Holdout**, 30 % at first) is the holdout. Its
  first day is set by the first run on a set, side and horizon and kept: later runs search only the bars before it,
  and the days since join the holdout. The search ranks every candidate on the older bars only, with purged
  walk-forward folds, net of the backtests' costs and again at double costs. The best (**Finalists to the holdout**) then meet the holdout once: Benjamini-Hochberg over
  every candidate this holdout has ever judged, Romano-Wolf's StepM and Hansen's SPA against "no rule", and the
  Deflated Sharpe with the true number tried. A finalist needs enough occurrences and a positive edge in at least 3
  of the 4 purged folds; a survivor passes every gate on the holdout: enough occurrences, q, StepM, a positive mean at
  double costs and a positive edge in most holdout years.
- **The run:** how the space was chosen, the symbols studied, the holdout's first day and how many runs have looked
  at it, the candidates of this run and of every run on this set, side and horizon, the notes, and **The other
  finalists** with the gate each failed. Most runs propose nothing; that is the honest answer when nothing survives.
- **Proposals:** each card has the rule in words and as an NT3 expression, its discovery and holdout numbers side by
  side (occurrences, mean net with its interval, median, hit rate, edge, t), the holdout's tests, the double-cost
  mean, the stability by fold, symbol, year and regime, what an NT4 follow-up would have recorded over the holdout,
  how many candidates it was chosen from, and **Why this may be luck**. A rule already proposed for the set, side and
  horizon is not proposed again. **Show** picks the proposals waiting and flagged, or all of them.
- **Approve:** makes the rule an NT2 watcher (every turn) on the same symbol or watchlist, with an NT4 follow-up plan
  at the horizon; a set of several typed symbols has to be saved as a watchlist first. Once its live record falls out
  of the holdout's interval of the mean net, the card is **Flagged for review**.
- **Test as a strategy:** adds the proposal's rule to the [Leaderboard](learn:guide-strategies#the-leaderboard) of the
  Position profile, where the next **Run** walks it beside the board's own families; the button then becomes **Open
  the Position leaderboard**. It can be used with **Approve**, without it, or after it. There the rule trades its own
  side only, closes after a number of bars (the horizon, or near it) and has the sizes of the board's other rules. The
  leaderboard runs it on its own symbols, over days the agent had already seen, so a good row there is not new
  evidence; the paper account after it is.
- **Dismiss:** asks why, in your words, and keeps the proposal in the log with the reason, still counted among the
  tries. It also goes into the [failure log](#the-failure-log).
- **Nightly:** with Settings › Quant's **Run every night** on, the backend runs the agent once a day after the close on
  the **Nightly set**, and sends its new proposals to Telegram when **Telegram on new nightly proposals** is on.
- What the agent cannot do: it finds conditions that held on these bars, among a closed list; the more candidates a
  set has seen, the stricter the tests get, and a survivor can still be luck. More in
  [Multiple testing](learn:multiple-testing).

## Paper agents

![A paper agent's replay: its figures and its equity against buy-and-hold](img/agents-paper.png)

A **paper agent** runs saved models over a window of the past, or forward from a day to now, in dollars, without
the clock: it runs when you ask. It is how to see what an account (or a portfolio) would have done.

- **Agent list:** the agents (an account is not listed here), each with its run (replay or forward) and whether it
  has started. With none yet the page says so, with **New paper agent** under the line, and the list comes with
  the first agent. **New paper agent** opens the panel:
  - **Name**, **Model** (the list holds every saved strategy, but only one saved from a leaderboard has symbols to
    trade; the panel lists them). Each model chosen is added to **Models** with its symbols; **Remove …** takes it
    out, and **Add a model** adds another;
  - with two models or more, **Weights** as a portfolio's ([Starting a portfolio](#starting-a-portfolio)), with
    **Save as my default** and **Reset to app default** for the target volatility (Settings › Agents);
  - **Capital** (dollars; what is out of the market earns Settings › Calculations' rate, as an account's);
  - **Use limits** (off at first): the strictest limits of its models' profiles, each on or off
    ([Limits and the kill switch](#limits-and-the-kill-switch));
  - **Start** (its first session);
  - **Run:** **Replay a window of the past** to an **End** day, or **Forward, to the last closed bar**;
  - **Create the agent** (it says what is missing), **Cancel**, **Close**, `Esc` or **Back**.
- **The agent:** its run, its model and its capital, and:
  - **Run to the last closed bar:** the first run freezes the model (a later change to the model does not reach
    the agent) and starts its journal; a replay runs to its end day, a forward agent to now. "Not started yet"
    until then.
  - After a run, each strategy is marked **In-sample**, **Partly in-sample** or **Out-of-sample**: bars up to the
    last day of its model's data (a Python strategy's: the day it was saved) were seen when it was made, so those
    results are not forward evidence; hover the mark for the day. A forward agent's [Track record](#track-record)
    counts only the sessions after that day.
  - **Symbol** and **Show trades on the chart:** the symbol's trades as markers on its chart.
  - **Delete** (a question that names the agent; **Delete** and its name confirms): the agent and its journal.
  - **Equity**, **Since start**, **Buy-and-hold** (the model's symbols at equal shares), **Open positions**,
    **Orders waiting** and **Expired unfilled**; the equity curve against buy-and-hold, "sold at the last closes"
    (**Scale:** **Auto**, **Linear** or **Log**); with limits, its **Risk** card; and the tabs **Positions**,
    **Orders waiting** and **Journal** (a symbol in the first two charts it, and a right-click opens [its
    menu](learn:guide-chart#the-symbol-menu)),
    and for a forward agent **Reconciliation** ([Reconciliation](#reconciliation)) and **Track record**
    ([Track record](#track-record)), its band also on its curve.
- A run checks that nothing changed since the agent froze (its definition, its copy of the model, a Python
  strategy's file); if anything did, the agent refuses to run: create a new one.
- A run that finds a past event different from the journal's (a bar made final, a dividend that rescaled the
  history) writes the new event and keeps the old one: the journal keeps the prices as they were known.

## Reviews

On demand, Claude reviews one profile's paper records and proposes what to test next. It explains and proposes;
it changes no account, agent, recommendation or model.

- **Profile:** Day, Swing, Position or Long-term (the one profile the Agents tabs share).
- **Model** and **Effort:** the Claude model and its effort (Settings › Claude's **Agent reviews**, Claude Opus 5.5 at
  medium at first); the month's spend shows under the button. **Review now** asks
  Claude. "Last review N days ago" says when it last ran; with none yet, "No review of the … profile yet" and a
  **Review the … profile** button that asks Claude. Without a key, one line says Claude is off, with the
  **How to turn it on** link.
- **What Claude reads:** since the previous review (the first: since each record started), and in all, the
  profile's live account, the portfolios that hold its models and its forward paper agents: their return against
  buy-and-hold, what each measured forward ([Track record](#track-record): the band's state, the forward Deflated
  Sharpe, the rolling Sharpe, its own MinTRL, the trades and the forecast's calibration), what the
  [Reconciliation](#reconciliation) found (the differences by reason, the slippage measured against the assumed),
  the stored recommendations with their regime, and the earlier reviews' hypotheses (their names and rules). Each
  symbol and each record is a letter; Claude sees no symbol, no record's name, no date, no holdout, no model's Sharpe
  and no band percentile. The review lists the letters ("record A: …, symbol A: …").
- **A review:** a summary, up to five **Observations**, and one to three **Hypotheses**. As in [Why](#why), every
  number in the text is one of the facts, filled in by ChartLab.
- **Hypotheses:** each is a strategy family in rules, on the profile. It is saved as an Idea (Strategy tab ›
  Ideas) and added to the profile's [leaderboard](learn:guide-strategies#the-leaderboard), where it is walked
  forward like any family: at once, or once the leaderboard running now ends (**Stop** on a leaderboard drops what
  was waiting: Run walks it later). Every configuration it tries is
  counted among the profile's trials, so every row's Deflated Sharpe on the leaderboard is deflated by it too: a
  hypothesis is not free. Under each: "Walked forward: median Deflated Sharpe …, beat buy-and-hold on … of …
  symbols (out of sample)", "Walking forward …", "Waiting …", "Not walked yet: Run on the … leaderboard walks it",
  or "the … leaderboard has never run" (run it first).
- **Claude off:** the reviews made before stay, with a note in place of **Review now**.

## What the agent does not tell you

- **That a recommendation will work.** A recommendation is what a model chosen on the past would do now. Its evidence
  is the model's past record, after the [trial count](learn:guide-strategies#the-trial-count-and-the-deflated-sharpe);
  everything in [What a backtest does not tell you](learn:guide-strategies#what-a-backtest-does-not-tell-you) holds
  here too.
- **Whether a short record means anything.** The [Track record](#track-record) says what each figure needs; under it,
  a good or bad start is mostly luck. Inside the band is not proof of an edge, only no evidence against it.
- **What you would hold.** The size is the Recommendations tab's capital over its count at today's price, not your
  portfolio, your other positions or your cash.
- **Your costs or taxes.** A recommendation prices a fill with the default commission and no slippage; an account with
  the profile's leaderboard costs; a paper agent with the backtest's defaults. None is your broker's, and none counts
  tax.
- **The real fill.** A fill follows the engine's rules on bars; a real order can fill at another price, partly, or
  not at all.
- **Anything about the shekel beyond the rate.** The account converts at the Bank of Israel's daily rate, not a
  bank's or a broker's exchange rate, and pays no conversion fee.
- **An exit you were not told about.** The recommendations show the exits that go with the position; between two
  closes, only the account (or a backtest) applies them.
