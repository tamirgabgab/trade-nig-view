# Reference

The terms the guide uses, each in one sentence with the section that explains it, and every keyboard shortcut of
the app.

## Glossary

Where a word means one thing in one place and another elsewhere, both are listed. The indicators' terms are in the
learn pages' own [Glossary](learn:glossary).

- **Account:** in the Agents view, a live paper account: one profile's saved model run on the real clock from an
  amount of shekels; at most one live account a profile ([Accounts](learn:guide-agents#accounts)), beside any number
  of portfolios, each an account of several models
  ([Starting a portfolio](learn:guide-agents#starting-a-portfolio)). Not a broker account: ChartLab has none.
  Elsewhere it is an amount of money: the Trade plan's **Account**, which sizes the plan
  ([Trade plan](learn:guide-indicators-and-analysis#trade-plan)), and the Planner's market account.
- **ADJ:** past prices lowered by the dividends paid since (splits are always adjusted, ADJ or not)
  ([Corporate actions and ADJ](learn:guide-data#corporate-actions-and-adj)).
- **Agent** (a paper agent): a saved model run over a window of the past or forward from a day, on demand, in
  dollars ([Paper agents](learn:guide-agents#paper-agents)). An account is an agent that runs on the clock.
- **As of:** a past day recommendations, a statistic or a run are read at, on the bars as they were known then
  ([Recommendations](learn:guide-agents#recommendations)).
- **Auction:** the official opening or closing cross of a US listing exchange
  ([Auctions and halts](learn:guide-data#auctions-and-halts)).
- **Backfill:** the background download of every symbol's history ([The backfill](learn:guide-data#the-backfill)).
- **Band:** two meanings. An account's **expectation band**: where its models' own records would put its equity, 90 %
  of them inside, with a lower line 95 % of them never cross ([Track record](learn:guide-agents#track-record),
  [Expectation band](learn:glossary#expectation-band)); and an indicator's band around the price, such as Bollinger
  Bands ([Bands and channels](learn:guide-indicators-and-analysis#bands-and-channels)).
- **Bar:** one interval's open, high, low, close and volume. A bar is **closed** once its interval has ended.
- **Break-even:** the price at which a position's stop moves to its entry price
  ([Exits and closes](learn:guide-strategies#exits-and-closes)).
- **Buy-and-hold:** the same capital put into the same symbols at the start and held, the yardstick of every backtest,
  leaderboard row, agent and account.
- **Calendar:** the [Calendar](learn:calendar) indicator (the weekday, the day, the month and trading-day counters,
  for strategies); the results panel's **Calendar** tab (each month's, year's and session's return); and the
  sidebar's **Open calendar**, the page of earnings, dividends, splits, holidays and the Bank of Israel's
  decisions ([The calendar](learn:guide-chart#the-calendar)).
- **Calibration:** how well a forecast's chances match what happened, scored by the Brier score against always
  forecasting the base rate: the forecast's P(up) under the recommendations and in the Track record, and the
  meta-label filter's P(earn) ([Capital split](learn:guide-agents#capital-split)).
- **Capital:** the money a run starts from: the symbol's currency in a backtest, dollars in the Recommendations tab
  or a paper agent, shekels in an account and in the Planner.
- **Capital split:** the Recommendations tab's card that splits its capital over the recommendations that leave a
  position, through the profile's limits ([Capital split](learn:guide-agents#capital-split)).
- **Context interval:** a longer interval a strategy may also read, once its bar has closed
  ([Trader profiles](learn:guide-strategies#trader-profiles)).
- **Cost:** the commission, slippage, spread and borrow a fill or a short pays ([Costs](learn:guide-strategies#costs)).
- **Decision bars** (decision interval): the bars a profile's strategy decides on, at each close
  ([Trader profiles](learn:guide-strategies#trader-profiles)).
- **Deflated Sharpe:** the chance that a Sharpe ratio beats the best of every configuration tried, given how many were
  tried ([The trial count and the Deflated Sharpe](learn:guide-strategies#the-trial-count-and-the-deflated-sharpe)).
  With one trial, as an account's forward Deflated Sharpe in the Track record, it is the chance the true Sharpe is
  above 0 ([Probabilistic Sharpe ratio](learn:glossary#probabilistic-sharpe-ratio)).
- **EPV** (events per parameter): the trades of the smaller class (won or lost) for each parameter of the meta-label
  filter's model; it picks the model, or none ([The meta-label filter](learn:guide-agents#the-meta-label-filter),
  [Events per parameter](learn:glossary#events-per-parameter-epv)).
- **Equity:** three meanings. What an account or a run is worth: its cash plus its positions sold at their last
  price. In the Planner's apartment, **Equity ₪** is the down payment ([Apartment](learn:guide-planner#apartment)).
  The Planner's **Equity** tab is your employer's stock plans, the ESPP and the RSU, against your salary's tax
  ([Equity](learn:guide-planner#equity)).
- **ESPP** (employee stock purchase plan): your employer's shares bought from your salary at a discount, offering by
  offering, in the Planner's Equity tab ([The ESPP plan](learn:guide-planner#the-espp-plan), [ESPP](learn:espp)).
- **ETH:** extended trading hours, before the open and after the close ([Extended hours](learn:guide-data#extended-hours)).
- **Evaluate:** the Strategy tab's **Evaluate**, the rules tested on bars they were not tuned on
  ([Evaluate](learn:guide-strategies#evaluate)). An account's verdict on its own record is its **Track record**
  (below).
- **Evidence:** what the leaderboard knew of a saved model when it was saved ([The evidence](learn:guide-agents#the-evidence)).
- **Expected value after costs (EV):** a recommendation's forecast return on its side, less the fills it still pays
  ([Reading a recommendation](learn:guide-agents#reading-a-recommendation)).
- **Family:** a rule set with numbers left open, which the leaderboard walks forward
  ([The leaderboard](learn:guide-strategies#the-leaderboard)).
- **Fill:** the price at which an order is taken, by the engine's rules on bars
  ([How orders fill](learn:guide-strategies#how-orders-fill)). Every fill in ChartLab is on paper.
- **Filter:** three meanings. The **meta-label filter** (below); a strategy's **Only while** groups, which hold its
  entries back ([The rule editor](learn:guide-strategies#the-rule-editor)); and in the learn pages, a calculation that
  smooths a series ([Filter](learn:glossary#filter)).
- **Forecast:** two meanings. The **Forecast** tab draws the next bars' OHLC ranges
  ([Forecast](learn:guide-indicators-and-analysis#forecast)); the **forecast** indicator, which the leaderboard's
  forecast families and a recommendation read, gives the chance of a rise and the expected return
  ([Forecast probability](learn:forecast-probability)).
- **Forward:** four meanings. A paper agent that runs from its start to the last closed bar now
  ([Paper agents](learn:guide-agents#paper-agents)); a **forward test**, a frozen model's record on data after it was
  chosen, as an account keeps, which the Track record's forward Sharpe measures
  ([Track record](learn:guide-agents#track-record), [Forward test](learn:glossary#forward-test)); a recommendation's
  **Forward record**, the symbol's closed trades in the profile's live account on its model
  ([The evidence](learn:guide-agents#the-evidence)); and "forward" in walk-forward (below).
- **Halt:** a trading pause of a symbol, a regulatory halt or a limit-up limit-down pause
  ([Auctions and halts](learn:guide-data#auctions-and-halts)).
- **Hold and Diversify:** the two ways the Equity tab's **Worlds** compares: keep every lot of the plans, or sell each
  lot by its plan's rule and put its net into the compared index ([Worlds](learn:guide-planner#worlds)).
- **Holdout:** the last 30 % of the symbols' common history, kept out of the leaderboard's choices and run once at the
  end ([The leaderboard](learn:guide-strategies#the-leaderboard)).
- **Hypothesis:** in a review, a strategy family in rules that Claude proposes; saved as an Idea and walked forward on
  the profile's leaderboard, where its configurations count as trials ([Reviews](learn:guide-agents#reviews)).
- **IEX:** one exchange, whose trades give the live price of US stocks and ETFs ([Live prices](learn:guide-data#live-prices)).
- **In-sample:** the data a choice was made on. In a walk-forward, a window's in-sample years; on a recommendation,
  any bar up to the last day of the data the model was chosen and checked on, holdout included
  ([Reading a recommendation](learn:guide-agents#reading-a-recommendation)).
- **Incubation:** a frozen model run on paper, on data after it was chosen, before anything is trusted to it: what an
  account does ([Accounts](learn:guide-agents#accounts), [Incubation](learn:glossary#incubation)).
- **Interval:** the length of a bar: 1 second to 1 month ([Intervals](learn:guide-chart#intervals)).
- **Journal:** an agent's or account's record of every event, never changed
  ([The journal and notifications](learn:guide-agents#the-journal-and-notifications)).
- **Kill switch:** an account's limit on its fall from its peak: crossed at a final bar's close, everything is sold
  at the next open and the account is **Stopped** for good
  ([Limits and the kill switch](learn:guide-agents#limits-and-the-kill-switch),
  [Kill switch](learn:glossary#kill-switch)).
- **Late** (a decision): written more than two minutes after the open it was meant for, because no backend ran at
  its close ([The journal and notifications](learn:guide-agents#the-journal-and-notifications)). In the
  Reconciliation, **Late** is a kind of difference and **Late decision** its reason
  ([Reconciliation](learn:guide-agents#reconciliation)).
- **Layout:** a saved arrangement of charts, symbols, indicators and settings ([Layouts](learn:guide-chart#layouts)).
- **Leaderboard:** a profile's families walked forward on several symbols and ranked out of sample
  ([The leaderboard](learn:guide-strategies#the-leaderboard)).
- **Learn page:** an indicator's or a concept's page, or a chapter of this guide, in the drawer on the right
  ([Help inside the app](learn:guide-getting-started#help-inside-the-app)).
- **Limit order:** an order that fills only at its price or better; a **stop** order fills from its price or worse; a
  **stop-limit** is a stop that becomes a limit ([How orders fill](learn:guide-strategies#how-orders-fill)).
- **Limits:** an account's caps on its exposure, a symbol's share and the positions held, its daily loss stop and its
  kill switch ([Limits and the kill switch](learn:guide-agents#limits-and-the-kill-switch)).
- **Log return:** $\ln(P_1/P_0)$, close to the percent change for small moves; the forecasts and a recommendation's EV
  use it.
- **Lot:** in the Equity tab, one ESPP purchase or one RSU vest, sold and taxed on its own
  ([The plans](learn:guide-planner#the-plans)).
- **Market order:** an order that fills at the next bar's open (by default), whatever its price.
- **Meta-label filter:** a second model that asks of each of a model's trades whether it will earn after costs, and
  passes on those it expects not to; shown only, so no recommendation, account or agent changes with it
  ([The meta-label filter](learn:guide-agents#the-meta-label-filter), [Meta-labeling](learn:glossary#meta-labeling)).
- **MinTRL** (minimum track record length): the out-of-sample record a Sharpe needs to stand above its trials' best
  ([The evidence](learn:guide-agents#the-evidence)); in the Track record, the months an account's record needs to tell
  its models' Sharpe from luck ([Track record](learn:guide-agents#track-record)).
- **Model:** in the Agents view and the leaderboard, a saved model: a strategy saved from a leaderboard row with
  **Save as vN**: its rules, the symbols it was validated on and its evidence
  ([The leaderboard](learn:guide-strategies#the-leaderboard)); a strategy you saved yourself is not one. Elsewhere a
  **Model** field picks Claude's model (the Strategy tab, the **Reviews** tab), the forecast's model
  ([Forecast](learn:guide-indicators-and-analysis#forecast)) or the Planner's purchase-price model; the meta-label
  filter's model is **Linear** or **GAM** ([The meta-label filter](learn:guide-agents#the-meta-label-filter)).
- **Out of sample:** the data after a choice was made, which it did not see ([Walk-forward](learn:guide-strategies#walk-forward)).
- **Pane:** a strip of the chart under the prices, for an oscillator or the volume
  ([On the chart](learn:guide-indicators-and-analysis#on-the-chart)).
- **Paper only:** no order leaves ChartLab; every order, fill and amount of money is ChartLab's own record
  ([Paper only](learn:guide-agents#paper-only)).
- **Portfolio:** the **Portfolio** card's portfolios: accounts that run several saved models on one amount of shekels
  ([Starting a portfolio](learn:guide-agents#starting-a-portfolio)). The Recommendations tab's split of its capital is
  its **Capital split** (above), and the Strategy tab's watchlist run on one capital is **All symbols together**
  ([All symbols together](learn:guide-strategies#all-symbols-together)).
- **Position:** three meanings: the **Position** profile (below); a holding, as in the **Positions** tabs; and the
  Risk tab's **Position**, an amount of money ([Risk](learn:guide-indicators-and-analysis#risk)).
- **Pre-registration:** fixing a rule and its thresholds before the data it is judged on: the meta-label filter's
  rule (its hash under its curve) and the Track record's thresholds were fixed in advance
  ([The meta-label filter](learn:guide-agents#the-meta-label-filter),
  [Pre-registration](learn:glossary#pre-registration)).
- **Profile:** a trader's style, Day, Swing, Position or Long-term: the bars it decides on, its trade cap, whether it
  holds overnight ([Trader profiles](learn:guide-strategies#trader-profiles)).
- **Provisional bar:** a bar filled in from another source while the SIP's is 15 minutes behind, drawn faded and
  replaced later; a "provisional" mark in an account is the newest minute's price during a session
  ([How late each one is](learn:guide-data#how-late-each-one-is)).
- **Purge and embargo:** leaving out of a refit's training every trade whose outcome was not known well before the
  window it is tested on: the meta-label filter's embargo is the profile's horizon
  ([The meta-label filter](learn:guide-agents#the-meta-label-filter),
  [Purge and embargo](learn:glossary#purge-and-embargo)).
- **Rate path:** the Planner's one path of the Bank of Israel rate and inflation, which replaces the index and every
  rate of the plan ([A rate path](learn:guide-planner#a-rate-path)); not a saved **scenario**, which keeps the
  Planner's tabs ([Compare](learn:guide-planner#compare)).
- **Reason:** two meanings. A difference's **Reason** in the Reconciliation (a corporate action, a halt, a missing
  bar, a provisional bar revised, a late decision, or unexplained)
  ([Reconciliation](learn:guide-agents#reconciliation)); and why a recommendation closes, or a trade closed (its exit
  rule, its time stop, the other side's entry, the session's end)
  ([Reading a recommendation](learn:guide-agents#reading-a-recommendation)). Claude's words on a recommendation are
  its **Why** (below).
- **Recommendation:** what a profile's saved model would do on one symbol after its last closed bar, written as an
  order, on the **Recommendations** tab ([Reading a recommendation](learn:guide-agents#reading-a-recommendation)).
- **Reconciliation:** an account's journal against the same model run again on the final bars, each difference with
  one reason or unexplained, and its fills against the market's quotes
  ([Reconciliation](learn:guide-agents#reconciliation), [Reconciliation](learn:glossary#reconciliation)).
- **Record:** three meanings. A model's **track record**, its out-of-sample record, which the MinTRL measures
  ([The evidence](learn:guide-agents#the-evidence)); a recommendation's **Forward record** (see Forward); and in the
  Track record and the Reviews, a **record** is the trading of an account, a portfolio or a forward paper agent
  ([Reviews](learn:guide-agents#reviews)).
- **Regime:** whether a series trends, mean-reverts or walks at random ([Regime](learn:guide-indicators-and-analysis#regime)).
- **Replay:** two meanings. **Bar replay** plays a chart's past bar by bar ([Bar replay](learn:guide-chart#bar-replay));
  a paper agent's **replay** runs a model over a window of the past ([Paper agents](learn:guide-agents#paper-agents)).
- **Research:** the **Sectors** view (sectors compared, [Sectors](learn:guide-research)), named Research before UX5; the Strategy tab's
  **Research** button and **Saved research** ([Research on a backtest](learn:guide-strategies#research-on-a-backtest)); and the ideas' research
  area.
- **Review:** Claude's review of one profile's paper records in the **Reviews** tab: a summary, observations and one
  to three hypotheses, read from what the Reconciliation and the Track record measured; it changes nothing
  ([Reviews](learn:guide-agents#reviews)). It is neither the Reconciliation nor the Track record.
- **Risk parity:** weights that give each symbol a target volatility over N times its volatility forecast, so a calm
  symbol gets more: the **Capital split**'s, a portfolio's or a paper agent's **Weights**, and the Strategy tab's
  watchlist ([Capital split](learn:guide-agents#capital-split),
  [Risk parity](learn:glossary#risk-parity)).
- **RSU** (restricted stock unit): shares your employer grants that vest over years, not paid for, in the Planner's
  Equity tab ([The RSU plan](learn:guide-planner#the-rsu-plan), [RSU](learn:rsu)).
- **Section 102:** the Israeli tax track of employee shares held by a trustee: after 24 months, part of a sale's gain
  is taxed as capital rather than as work income ([Section 102](learn:section-102)).
- **Session:** a market's trading day, from its open to its close (a coin's: a UTC day). "For this session" in the
  chart's settings and a **practice session** mean the app's own: until a reload, or one practice run.
- **Sharpe ratio:** the mean return over its standard deviation, annualised.
- **Side:** long, short, or both. "Both" is written **Long and short** in the panels, "long and short" in the
  leaderboard, and "long+short" in a saved model's name (long only, long+short, short only).
- **Signal:** a rule true at a bar's close: an entry or an exit ([Signals on the chart](learn:guide-strategies#signals-on-the-chart)).
- **SIP:** the consolidated tape of every US exchange, Alpaca's 15-minute-late source of US bars
  ([The sources](learn:guide-data#the-sources)).
- **Slippage:** a fill's distance from the bar's price against the trade ([Costs](learn:guide-strategies#costs)).
- **Spread:** the gap between the bid and the ask ([Seconds and the spread](learn:guide-data#seconds-and-the-spread)).
- **Stop** (an exit): the price that closes a position at a loss ([Exits and closes](learn:guide-strategies#exits-and-closes));
  a stop order enters at a price ([How orders fill](learn:guide-strategies#how-orders-fill)); an account's daily loss
  **stop** holds its entries back until the next session, and an account **Stopped** by its kill switch is stopped
  for good ([Limits and the kill switch](learn:guide-agents#limits-and-the-kill-switch)).
- **Survivorship:** the bias of studying today's members only, which survived ([Survivorship](learn:guide-research#survivorship)).
- **Sweep:** a backtest over a grid of a strategy's numbers ([Sweep](learn:guide-strategies#sweep)).
- **Synthetic symbol:** a series made in ChartLab, prefixed `SYN:` ([Synthetic symbols](learn:guide-planner#synthetic-symbols)).
- **Target:** the price that closes a position at a gain; a second target closes the rest
  ([Exits and closes](learn:guide-strategies#exits-and-closes)).
- **Time in force:** how long a priced order waits: the day, a number of bars, or until cancelled
  ([How orders fill](learn:guide-strategies#how-orders-fill)).
- **Track record:** two meanings. An account's or a forward paper agent's **Track record** tab: whether its record
  is what its models' evidence expected ([Track record](learn:guide-agents#track-record)); and a recommendation's
  **Track record** line, the model's out-of-sample record in years against the MinTRL
  ([The evidence](learn:guide-agents#the-evidence)).
- **Trade cap:** the most trades a profile opens in a period ([Trader profiles](learn:guide-strategies#trader-profiles)).
- **Trailing stop:** a stop that follows the price ([Exits and closes](learn:guide-strategies#exits-and-closes)).
- **Trial:** one configuration tried on a symbol; the trial count deflates every Sharpe
  ([The trial count and the Deflated Sharpe](learn:guide-strategies#the-trial-count-and-the-deflated-sharpe)). A
  review's hypothesis and the meta-label filter's configurations count as the profile's trials too.
- **Universe:** the 135 symbols ChartLab knows by name (`backend\config\universe.toml`) and backfills.
- **VaR, ES:** value at risk, a loss exceeded only rarely (at its confidence level), and expected shortfall, the
  mean loss beyond it ([Risk](learn:guide-indicators-and-analysis#risk)).
- **Walk-forward:** choosing on a window, trading the next span, and moving on ([Walk-forward](learn:guide-strategies#walk-forward)).
- **Warm-up:** the first bars an indicator needs before its first value ([Warm-up](learn:warm-up)).
- **Watchlist:** a list of symbols in the sidebar ([The watchlist](learn:guide-chart#the-watchlist)).
- **Why:** a recommendation's explanation in words by Claude (**Explain**), every number in it one of the card's own; it
  changes nothing ([Why](learn:guide-agents#why)).
- **Worlds** (simulated worlds): many possible histories drawn from the past, on which a plan runs to show a spread
  rather than one number: Compare's and Withdraw's **Simulate**, and the Equity tab's **Worlds**
  ([Compare](learn:guide-planner#compare), [Worlds](learn:guide-planner#worlds),
  [Simulated worlds](learn:simulated-worlds)).

## Keyboard shortcuts

**Show keyboard shortcuts** (`?` on every view) lists the same table. The "Every view" keys work on every view; the
chart's work on the chart only. While a dialog is open the shortcuts wait, except `Ctrl+S`, which saves the layout
on any view; `Ctrl+K` and `Ctrl+/` work even in a text field. On a Mac `Cmd` stands for `Ctrl`, as the
dialog says under the table. `Esc` also cancels a drawing in progress.

| Where | Keys | Action |
|---|---|---|
| Every view | `Ctrl+K` | Open the command palette (symbols, actions, settings, what you saved, a calculator) |
| Every view | `Ctrl+/` | Open or close the Claude chat |
| Every view | `?` | Show keyboard shortcuts |
| Every view | `Alt+Shift+1–9` `Alt+Shift+0` | Go to Chart, Markets, Sectors, Planner, Agents, the Calendar, the Screener, the Watch board, the Portfolio or (0) Today |
| Every view | `Alt+←` | Back: the place before, or close the open dialog |
| Every view | `Alt+Q` | Quick look at the focused row’s symbol, or close it |
| Every view | `Alt+Shift+M` | Hide or show your amounts |
| Every view | `Alt+click` | Where a number comes from (with Alt held, the pointer shows a number that has it) |
| Every view | `Alt+W` | Explain mode: each number with an explanation is a button |
| Every view | `Ctrl+S` | Save the layout |
| Every view | `Ctrl+Enter` | Run, in a field of the Planner’s Market, Apartment, Compare or Withdraw, or of Strategy’s Build or Backtest |
| Every view | `Esc` | Close a dialog, panel or menu |
| Chart | `A–Z` | Search a symbol (start typing a ticker) |
| Chart | `Space` `Alt+↓` | Next symbol of the watchlist |
| Chart | `Shift+Space` `Alt+↑` | Previous symbol of the watchlist |
| Chart | `,` | Type an interval: 15, 4h, D, W or M, then Enter |
| Chart | `/` | Add an indicator |
| Chart | `F` | Star the highlighted indicator (in the indicators list) |
| Chart | `Alt+S` | Copy the chart image |
| Chart | `Alt+R` | Reset the chart view |
| Chart | `Alt+1–4` | Make chart 1 to 4 of the grid the active one |
| Chart | `Alt+A` | Create an alert |
| Chart | `Ctrl+F` | Find where a condition became true on the chart; Enter and Shift+Enter move |
| Chart | `Shift+→` | Next bar in a bar replay |
| Chart | `Ctrl+Z` | Undo the last chart change |
| Chart | `Ctrl+Y` `Ctrl+Shift+Z` | Redo |
| Lists and menus | `↑` `↓` | Move the selection |
| Lists and menus | `Enter` | Pick the selected item |
| Lists and menus | `Tab` | Move to the next control |
| Lists and menus | `Ctrl+click` `Ctrl+Space` | Pick a row for one action on several symbols (Ctrl+Space in the watchlist) |
| Lists and menus | `Shift+click` | Pick the rows from the last one picked to this |
| Tabs | `←` `→` | The previous or next tab |
| Tabs | `Home` `End` | The first or last tab |
| Toolbars | `↑` `↓` | Move along the drawing toolbar or the sidebar's icons |
| Toolbars | `Home` `End` | Their first or last button |
| Toolbars | `→` | Open a drawing tool group's list |
| Drawing | `Alt+T` | Trend line |
| Drawing | `Alt+H` | Horizontal line |
| Drawing | `Alt+V` | Vertical line |
| Drawing | `Alt+F` | Fib retracement |
| Drawing | `Shift` | Keep a line at 45 degrees while drawing |
| Drawing | `Del` | Delete the selected drawing |
| Drawing | `Alt+Shift+H` | Hide or show all drawings |

The command palette's commands are in [Keyboard shortcuts and the command palette](learn:guide-chart#keyboard-shortcuts-and-the-command-palette).
