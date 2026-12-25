# Strategies

How to describe a trading rule, run it over a symbol's past, and check how much of the result could be luck,
overfitting or costs. Everything here is paper research on past bars: nothing places an order, and a good past
result is not a forecast. The Strategy tab says so at its bottom: "Paper research only, not investment advice."

![The Strategy tab with a backtest and its results under the chart](img/strategy-backtest.png)

## The Strategy tab

The **Strategy** tab is in the sidebar's **Strategy** group. It has five sections, each under a heading you click
to fold or unfold it:

- **Build:** the **trader profile** buttons (their facts behind **About the <profile> profile**, the "i"),
  **Describe a strategy** (only when Claude is on), the **Strategy** list, the rules or the Python file's fields,
  the trade cap, the position size, **Show signals on the chart**, and the strategy's **Name** and **Save
  strategy**;
- **Backtest:** its costs and dates, **Run backtest**, after a run **Research**, **Saved runs** and **Saved
  research**;
- **Evaluate:** the sweep, the walk-forward and the luck check, and **Across the watchlist**;
- **Leaderboard:** the profile's leaderboard, its method behind **How the leaderboard ranks** (the "?");
- **Ideas:** Claude's ideas toward a goal, and the ideas kept from a sweep or a walk-forward.

The anchor menu at the top (**Build**, **Backtest**, **Evaluate**, **Leaderboard**, **Ideas**) stays in view while
the tab scrolls: an anchor unfolds its section and goes to it, and the section in view is marked. Build and
Backtest are open at first; the sections stay as you leave them. When Claude is off, one line under the menu says
so, with a link to turning it on.

Every backtest, evaluation and watchlist run opens its results in the **results panel** under the chart (see
[The results panel](#the-results-panel)): the numbers are there only. A backtest's **Research** and its saved
research show in the Backtest section, and the ideas' cards in Ideas. A reload keeps the tab: the sidebar's tab,
the strategy with its unsaved changes, the capital and the costs, and the last backtest, which is run again (it is
not counted as a new trial) and shown on the results tab it was on; a saved run opened from
[Saved runs](#saved-runs) is shown again as it was saved.

## Trader profiles

A profile fixes the bars a strategy decides on, the longer bars it may also read, how many trades it may open and
whether it holds overnight. The tab opens on **Position**.

| Profile | Decides on | Context (read once closed) | Trade cap (default) | Overnight |
|---|---|---|---|---|
| Day | 5m (default) or 15m | 1h, 4h, 1D, 1W, 1M | 10 a day | flat at the close |
| Swing | 1h | 4h, 1D, 1W, 1M | 10 a week | held |
| Position | 1D | 1W, 1M | 10 a month | held |
| Long-term | 1W (default) or 1M | 1M | 12 a year | held |

- **Day**, **Swing**, **Position**, **Long-term:** choose the profile. Choosing one clears the strategy in the tab
  and moves the chart to the profile's first decision interval, unless it is already on one of them.
- Under the buttons, the profile's description. **About the <profile> profile** (the "i" beside them) opens its
  facts (**Decides on**, **Context**, **Trade cap**, **Overnight**) and a link to its learn page; Esc closes it.
- **Day** closes every position at the end of the cash session (13:00 on NYSE half days) and opens nothing on a bar
  that ends within 15 minutes of the close. A futures or currency symbol has no session end, so a Day position
  there is held overnight; a coin's day ends at midnight UTC.
- Day reads 5m and 1h bars, Swing 1h bars: both need the intraday history of
  [the backfill](learn:guide-data#the-backfill). Position and Long-term read daily bars only.
- More in [Day](learn:profile-day), [Swing](learn:profile-swing), [Position](learn:profile-position) and
  [Long-term](learn:profile-long-term).

## Building a strategy

A strategy is a document: its profile, its entries and exits for the long and the short side, its exits by level
(stop, target, trailing stop, time stop), its position size and its trade cap. There are three ways to write one,
and all three end in the same document, run by the same engine.

### Choosing a strategy

- **Strategy:** the list. **Choose…** (empty); **From Claude: <name>** after you take Claude's answer; **New › New
  rules strategy**; **Models** (this profile's models, saved from its [leaderboard](#the-leaderboard)); **My
  strategies** (the strategies of this profile you saved yourself); **Examples** (the built-in ones, all of the
  Position profile: MA 20/50 cross with the weekly trend, RSI reversion outside trends, Monday open to Wednesday
  close); **Built-in daily rules (read only)**, ChartLab's five daily rules, which the backtester, the agents and
  the History tab read (learn pages: [closing high](learn:daily-close-high), [bull flag](learn:daily-bull-flag),
  [reclaim of the mean](learn:daily-reclaim-mean), [RSI under 30](learn:daily-rsi-oversold),
  [oversold bounce](learn:daily-oversold-bounce)); and **Python files** (`<file>.py`, listed under every profile).
- Under it, the strategy's description and its rules in words: "enter when …", "Enters with …" (a priced entry
  order, see [How orders fill](#how-orders-fill)), "exit when …", "Entries only while …", "Also exits on the other
  side's entry", "Then …" (the break-even and the second target; see [Exits and closes](#exits-and-closes)) and
  its size when it is not all of the equity.
- **Trades a day / week / month / year at most:** the trade cap, 1 to 10,000, saved with the strategy. It counts
  the entries that open, in the period of their fill; an entry over the cap is refused and counted. Exits are
  never refused.

### The rule editor

**New rules strategy** opens the editor; any other rules strategy opens read-only, with **Edit rules** to change
it and **Done editing** to close the editor.

- **Long: enter when**, **Long: exit when**, **Short: enter when**, **Short: exit when:** each section is a list
  of groups. The rows of a group must all hold (**+ and** adds a row); any group is enough (**+ or** adds a group,
  **+ rule** the first one). **Remove** deletes a row; the last row takes its group with it.
- **Only while:** filters. Entries of both sides open only while one of these groups holds; exits ignore them.
- **A row:** a left operand, an operator and a right operand.
  - **Left** (`<row>: left`): a price (open, high, low, close) or any output of any indicator. **Right**
    (`<row>: right`): the same, or a number.
  - **Operator** (`<row>: operator`): `>`, `<`, **crosses above** (above now, at or below on the bar before),
    **crosses below**, `=` and **is one of** (a set of values).
  - An indicator shows its settings as fields (**Length**, **Source**, **Offset**, and so on; its on/off switches
    are not shown), and every price or indicator has **bars ago** (0 to 500).
  - **Left interval** / **right interval:** on the decision bars, or on one of the profile's context intervals
    ("1W (closed bars)"): every one of 1h, 4h, 1D, 1W and 1M longer than the decision bars. A context value
    reaches a decision bar only after its bar has ended: a day's value arrives on the next session's first bar, a
    week's on the next week's first bar, a 4h block's once it has ended. It is the series the chart draws for
    an indicator with the same **Interval** ([Indicator settings](learn:guide-indicators-and-analysis#indicator-settings)),
    bar for bar. An indicator that cannot take another interval (VWAP, the opening range, pivots and the like)
    has no interval list.
  - A value an indicator has not warmed up yet makes the row false on that bar.
- **The calendar:** the **Calendar** indicator's outputs (weekday, day of the month, month, hour, minute, trading
  day of the month and trading days left) make rules like "Monday to Wednesday". A weekday or month on the left
  shows names (**Mon** … **Sun**, **Jan** … **Dec**); with **is one of** they are toggle buttons. Its own settings
  pick the calendar (by exchange, NYSE, TASE weekdays, Monday to Friday, every day) and the time zone.
- **Fill** (`<section> fill`): **at the next open** (the default), **at this bar's open** or **at this bar's
  close**. The last two only for a section whose rules (and for entries, the filters) are calendar values or
  numbers, which are known before the bar; any other rule sends the fill back to the next open.
- The editor has no fields for the exits by level (stop, target, trailing stop, time stop): they come with an
  example, Claude's answer or a saved strategy, and are kept when you edit the rules.
- The backend's limits (8 groups, 8 rows a group, 12 indicators) are checked at the run, which then says what is
  over.

### In plain words, through Claude

With an `ANTHROPIC_API_KEY` in `.env`, **Describe a strategy** turns a description into a rules strategy. Without
one, **Describe a strategy** is not shown: the single line under the anchor menu says Claude is off (no
description, no ideas, no Claude's families), with a **How to turn it on** link to
[Keys](learn:guide-getting-started#keys); Ideas and the leaderboard then show only what is saved.

- **In your own words** (up to 4,000 characters): the description. The request also sends today's date, the
  chart's symbol and interval and the tab's profile.
- **Model** (Claude Opus 5.5 at first, Sonnet 5.5 or Haiku 5.5) and **Effort** (low, medium, high, xhigh or max):
  each Claude picker starts at its task's in [Settings › Claude](learn:guide-settings#claude), and the month's
  spend shows under its button.
- **Translate:** sends it. The answer is checked like a strategy from the editor; a failing answer goes back to
  Claude once with the error.
- **Claude's answer:** what Claude understood, its assumptions, its open questions, the rules in words and the
  run it suggests (a symbol, an interval and dates), with the tokens and the estimated cost of the call.
- **Use this strategy:** puts it in the tab as **From Claude: <name>**, switches the profile, the chart's symbol
  and interval to the suggested run and fills **From** and **To**. Nothing runs until **Run backtest**.
- **A correction** and **Send correction:** continue the conversation (up to 20 answers); **Start over** clears
  it. The conversation lives in the tab only.
- An answer written as Python is shown in full and never run: **File name**, **I have read this code** and **Save
  to strategies/** write it as a new file (an existing name is refused), and the tab then takes it.

### A Python file

A file in the `strategies\` folder of the app is a strategy: a `SPEC` with its description and parameters, and a
function `signals(bars, params, ind)` that returns the long and short entries and exits, one value per bar
(`strategies\README.md` has the contract and an example).

- The tab lists every file whose name does not start with `_`, under every profile; its parameters show as fields
  (a number or a checkbox), with the file's defaults. The example `breakout_weekly_trend.py` has **Breakout bars**
  (55) and **Weekly SMA** (30).
- A file is read again when it changes on disk. A file with an error is listed with its error.
- **The lookahead check:** before a run, the signals are computed again on shorter stretches of the history (a
  sixth, two sixths … and all but the last bar); a signal that changes once later bars are added refuses the run
  and names the bar. It catches most look-ahead, not all.
- A file runs with the app's own rights: run only code you have read. Its signals fill at the next open unless the strategy carries an entry order (see
  [How orders fill](#how-orders-fill)).

### Position size

**Position size** is saved with the strategy:

- **A share of the equity** (the default, **% of the equity**, 100): that share of the equity at the entry.
- **Fixed units** (**Units**) or **Fixed money** (**Money**, in the symbol's currency).
- **Fixed risk at the stop** (**% of the equity at risk**, 1 at first): the size that loses that share of the
  equity if the stop is hit. Only for a strategy with a stop.
- **Volatility target** (**Target volatility % a year**, 15 at first): the equity times the target over the
  forecast yearly volatility at the bar before. **Volatility forecast:** **HAR** (fitted on the decision bars
  themselves, refitted every 20 bars) or **HAR-RV** (from 5-minute bars; only on daily bars of a US stock, an
  ETF or a coin, otherwise nothing opens and a note says why).
- **Cap the one-bar 99% VaR** and **VaR at most, % of the equity** (2 at first): a smaller size when the side's
  historical one-bar 99 % VaR, over the last 250 returns, would lose more than that share.
- Units are rounded down for stocks and ETFs. An entry that gets no size (no stop, no forecast or VaR yet, less than
  one unit) opens nothing and is counted.
- More in [Position sizing](learn:position-sizing).

### Saving a strategy

- **Name** and **Save strategy:** save the strategy in the app's database (`data\app.db`), not in git: its profile,
  rules or file and parameters, exits, size and cap. The dates and the costs of the backtest are not saved.
- Saving under the strategy's own name updates it; a name another strategy has is refused. An example or a file
  saved under a name becomes a saved copy.
- **Delete** (a saved strategy only) asks first; examples and Python files stay.
- **Unsaved changes** shows beside the list while the strategy differs from its saved version (or from its example
  or file), and for new rules or Claude's strategy until they are saved. After a reload with such a draft, a
  message says **Draft restored**; its **Discard** goes back to the saved version (or to **Choose…** when there is
  none).

## Signals on the chart

- **Show signals on the chart** / **Hide signals:** draws where the strategy would enter and exit on the chart's
  bars: ▲ long entries, ● long exits, ▼ short entries, ● short exits, ■ bars where both entries fire. A table
  counts each kind over the bars loaded.
- The signals are computed on the profile's decision bars; on any other interval, **Switch the chart to <interval>**
  moves the chart there.
- Signals are rules firing, not trades: the cap, a position already held and the exits decide which of them
  become trades.

## The backtest

**Backtest** runs the strategy on the chart's symbol, from **From** to **To**, on the chart's interval when it is a
decision interval of the profile (otherwise the profile's first one). The indicators warm up on the bars before
**From**.

- **Capital** (100,000 at first, in the symbol's currency), **Commission % a fill** (0.05; 0.25 on a coin until you
  type one) and **Slippage, bps** (0).
- **From** and **To** (DD/MM/YYYY, both included; **Choose From / To on a calendar**): empty means the first and
  the last bar. At least two bars must follow **From**.
- **More costs:** see [Costs](#costs).
- **Run backtest:** runs it and opens the results panel. The same query is not run twice in a session. **Ctrl+Enter**
  (⌘+Enter on a Mac) in any field of Build and Backtest does the same.
- Once the strategy, a cost, the capital or a date differs from what the results ran with, a line over them says "The
  strategy, its costs or its dates changed since this run." and they are dimmed until **Run again** or until the value
  is put back. Another symbol on the chart does not mark them (they name their own), and a saved run is never marked.
- After a run: a line saying it is done (its numbers are in the results panel, not repeated here), **Open the
  results** (while the panel is closed), **Show trades on the chart** / **Hide trades on the chart** (boxes from
  entry to exit, green for a gain and red for a loss, labelled with the return) and **Research** (see
  [Research on a backtest](#research-on-a-backtest)).
- Every run is recorded among the strategy's trials on the symbol (see
  [The trial count and the Deflated Sharpe](#the-trial-count-and-the-deflated-sharpe)), and saved under
  [Saved runs](#saved-runs).

### Costs

The costs are settings of the run, kept across a reload and not saved with the strategy. The form opens with
[Settings › Backtests](learn:guide-settings#backtests) and follows it until a cost or the capital is typed;
**Save as my default** writes the form's values there (a coin's commission as **A coin’s commission**), and
**Reset to app default** puts the app's back and follows Settings again.

- **Commission % a fill:** a percent of each fill's traded value.
- **Slippage, bps:** each fill moves against you by this fraction of the price.
- Under **More costs:**
  - **Commission a unit** and **Commission a fill:** fixed amounts added to the percent.
  - **Slippage, % of the bar before's range:** a further move by a share of the previous bar's high-low range.
  - **Short borrow % a year:** a short pays this share of its value a year, charged at each close: 1 until a
    cost is typed for a strategy that shorts on the s-score (`residual_mr`), as the leaderboard charges; 0 otherwise.
  - **Measured spread:** **Quoted (bid-ask)** (sent by default), **Paid by trades** or **Off**. Each fill on an
    intraday bar pays half the symbol's spread at that time of day, from the table the app samples
    ([Seconds and the spread](learn:guide-data#seconds-and-the-spread)); daily bars, and a symbol not sampled yet,
    pay none.
  - **Auction fills:** see [How orders fill](#how-orders-fill).

### The results panel

![The results of a walk-forward under the chart](img/strategy-evaluate.png)

The panel under the chart holds every run's results, each as a tab; drag its top edge to resize it, and **Close the
results** to hide it. Its header names the symbol, interval, bars and costs (*Saved run* first for a run opened from
[Saved runs](#saved-runs)). A strip of key numbers (net profit,
net annual return, Sharpe, max drawdown, trades) compares the strategy with buy-and-hold over the same bars: all
the capital bought at the first traded open and sold at the last close, at the same costs.

- **Overview:** the equity against buy-and-hold, the drawdowns below, the five deepest periods under water shaded
  (each names its depth and dates in its tooltip). **Scale:** **Auto**, **Linear** or **Log**.
- **Performance:** net profit, net annual return (CAGR), total return, max drawdown, Sharpe, trades, win rate,
  profit factor and exposure; then **Trades by side** (all, long, short); then the notes on the run: the hindsight
  ceiling, the decisions (see [Exits and closes](#exits-and-closes)), the bars, dates, costs, size and cap, and
  the spread, auction, halt and volatility notes.
- **Trades:** every trade with its entry, exit, reason, bars, profit, return, cumulative return and the best and
  worst move while held (MFE, MAE). **Show trade N on the chart** moves the chart to it.
- **Download CSV** in the header: on **Overview** the equity and buy-and-hold's at each bar, on **Trades** every
  trade, on **Risk over time** both tables of drawdown periods, as a [CSV file](learn:guide-chart#csv-files) named by the symbol, the interval and the strategy.
- **Calendar:** each month's and year's return, and each session's as a square (up to two years of sessions), then
  the strategy's **Factor exposure**: its equity's daily returns on SPY and on MTUM, QUAL, VLUE, USMV and IWM less
  SPY, with Newey-West t-statistics, each factor's part of the return a year and a sentence (long-only tilts, not the
  academic factors; [learn page](learn:factor-exposure)).
- **Risk over time:** the five deepest periods under water of the strategy and of buy-and-hold, each with its start,
  trough, recovery (*not yet* when still under water), depth, and the sessions **Down**, **To recover** and in
  **Total** on the symbol's calendar (the calendar days in each count's tooltip). Under them the rolling **Sharpe**
  and **volatility** of both and the strategy's **beta** to the symbol, on session returns with Settings ›
  Calculations' sigma and risk-free rate. **Rolling window:** **63**, **126** or **252** sessions. Weekly and
  monthly bars have the periods only ([learn page](learn:drawdowns-rolling)).
- **Print report** in the header, on every tab of a run (a saved one's too): the run on one or two A4 pages, through
  the browser's own print dialog, where **Save as PDF** is the browser's. See [The printed report](#the-printed-report).
- **Compare:** two saved runs side by side, once you pick them in [Saved runs](#saved-runs).
- The tabs of [Evaluate](#evaluate), [the watchlist](#across-the-watchlist) and [practice](#replay-and-practice)
  join these when you run them.

### The printed report

**Print report** lays the run out for paper and opens the print dialog; the report goes when the dialog closes, so
printing anything else is as before. It is always dark on white, whatever the app's theme, in A4 portrait, and its
charts print as lines (vectors), not pictures:

- **The first page:** the strategy's name, the symbol and interval, the first and last bars, the bars, the
  capital, the costs and the profile; the key numbers against buy-and-hold; the equity with its drawdown strip and
  the five deepest periods shaded; the **Performance** table and **Trades by side**; the five deepest drawdowns;
  the rolling **Sharpe** and **volatility** over 63 sessions (none on weekly and monthly bars, nor on a run shorter
  than 63 sessions).
- **The second page:** the monthly returns and the first 10 trades (the heading says how many there are).

### Saved runs

Every backtest that finishes is saved on its own, with its request and everything its results showed (a replay's
view of a run is not). **Saved runs** lists them: the runs you keep first, then the others, newest first, each with
its strategy (its saved name, an example's or a Python file's; *Unsaved* for a draft), the symbol and interval, its
first and last bars, its return and buy-and-hold's, and the day it ran.

- The newest 50 runs are kept, within 100 MB together; a new run pushes out the oldest, without asking. The same
  run again (the same request on the same bars, as after a reload) is not saved twice.
- **Open** shows a run in the results panel as it was saved: nothing runs again, and it is not counted as a trial,
  even when the cache has grown since or its strategy was deleted.
- **Keep** names a run (its strategy's name at first; **Enter** keeps it, **Esc** gives up) and keeps it for good,
  outside the 50. **Unkeep** puts it back among them, without its name.
- **Delete** removes a run; **Undo** in the message puts it back (within the hour).
- **Pick** two runs and **Compare** opens them in the results panel's **Compare** tab: both equities as a cumulative
  return from each run's own capital, on one time axis; their metrics with **B − A** (in points for a percentage);
  and **Differs**, every setting that differs between them (the symbol, the interval, the dates, a cost, a rule's
  number), the bars when the same request ran on a cache that grew, and a Python file edited between them. Any two
  runs compare, on other symbols, bars or capitals too. Picking a third drops the first.

### Research on a backtest

After a run, **Research** runs tens of variations of it at once and shows how much of the result holds:

- **By year:** each calendar year's return against buy-and-hold, with its trades.
- **Costs:** the run again at 0, 1, 2 and 4 times its commission (0.05 % as the unit when the commission is 0),
  and the commission at which the profit is gone (with interest on idle cash, the profit above what that cash alone
  earned). Only the commission changes: slippage, borrow and spread stay.
- **Variations:** every number of the strategy (an indicator's setting, a threshold, a stop or target, the time
  stop, the cap, a Python parameter) moved one at a time by −50, −25, −10, +10, +25 and +50 %: how many did better
  than this run. **All variations** lists them.
- **The watchlist:** the strategy on the other symbols of the open watchlist, from the bars already stored (nothing
  is downloaded).
- **Market regime when entering** and the volatility terciles: the trades grouped by the [regime](learn:market-regime)
  and by the forecast volatility at their entry.
- **The luck check:** the strategy on 50 shuffled copies of the symbol, whose daily bars are cut into 21-day blocks
  and put in another order (the same first and last price, the same bars, another path): the share of copies this
  run beat (**Copies by total return**). Only on daily and longer bars: none for the Day and Swing profiles, nor
  with HAR-RV sizing.
- A summary in words, built from the numbers.
- **Explain in words** (with Claude, its **Model** and **Effort**): Claude reads the numbers, not the bars, and
  says where the result holds and where it is fragile. It is told not to predict or advise.
- **Research name** and **Save research:** keep it, with Claude's explanation, to reopen under
  [Saved research](#saved-research).

The main run and the variations count among the trials; the cost rows and the copies do not.

### Saved research

- **Saved research:** reopens a saved research as it was run; nothing runs again. **Delete research** asks first.
- **Explain in words** on a reopened research saves the explanation into it.

## Evaluate

**Evaluate** tests the rules on bars they were not tuned on, and corrects for every configuration you tried.

- **Number** (`<number> (<base>)`) and its **Min**, **Max** and **Step:** the first number to move, from −50 % to
  +50 % of its value at first. **Second number** (**None** at first) adds a second axis with its own fields.
- **Best by:** **Sharpe** (the default), **Net annual return**, **Calmar** or **Net profit**.
- **In sample, years** (3), **Out of sample, years** (1) and **Anchored** (off): the walk-forward's windows.
- **Sweep**, **Walk-forward** and **Luck & skill:** run each into its tab of the results panel. The note under
  them counts the points of the grid.

### Sweep

Every point of the grid (up to 400) runs on the same bars as the backtest, and the tab shows them as a heat map,
the best one outlined.

- Next to it: the mean of the best point's neighbours ("a peak, not a plateau" when it is under half the best),
  the **probability of backtest overfitting** (PBO: the bars split into 10 blocks, and over the 252 ways to take
  half of them, how often the best point of one half ranked below the median of the other), and the
  [Deflated Sharpe](#the-trial-count-and-the-deflated-sharpe).
- **Tests on the family** (QB3): the points as one family against buy-and-hold on the same bars, with Settings ›
  Quant's **Family of strategies**: the best point **Survives the family** or **Does not survive the family** (in
  words, with its q-value and p-value), how many distinct points survive (Romano-Wolf StepM) and are discoveries at
  the false discovery rate (Benjamini-Hochberg), Hansen's SPA p-values, and "t above 3" where it applies. Each cell's
  tooltip says it too. A survivor is a candidate to study. More in [Tests on a family](learn:multiple-testing).
- The best point is saved as an idea ("<name>, swept") in [Ideas](#ideas).
- Nothing is held out: a sweep shows how the result depends on the numbers, never how they would have done.

### Walk-forward

The history is cut into windows: the in-sample years, then the out-of-sample span that follows them, rolling
forward to the last bar (with **Anchored**, the in-sample span always starts at the first bar).

- In each window, every point (up to 100) trades only the in-sample bars; the best one trades the next span, from
  the equity the earlier windows left. A position still open at a window's end closes there.
- The tab shows the stitched out-of-sample equity against buy-and-hold, its metrics, the **Windows** table (each
  window's choice, its in-sample score and its return out of sample) and warnings: fewer than 5 trades out of
  sample, a result under buy-and-hold, an **efficiency** (the out-of-sample annual return over the in-sample one)
  under 50 %, or a Deflated Sharpe under 95 %.
- The last window's choice is saved as an idea ("<name>, walk-forward").

### Luck and skill

The same backtest redrawn 1,000 times (Settings › Calculations' **Luck check draws**, from its **Seed**; the
results say which) two ways: its **trades** drawn again with replacement, and its **bars** in
blocks of about a month. Each gives the 5 %, median and 95 % net annual return, total return and deepest drawdown,
and the share of draws that lost money. Beside them, the **Probabilistic Sharpe** (the chance the true Sharpe is
above 0, from this one run) and the Deflated Sharpe. Under them, its excess over buy-and-hold on the same bars,
redrawn in blocks of Settings › Quant's **Mean block**: **Survives the family** (a family of one) or not, with its
p-value.

### The trial count and the Deflated Sharpe

- **Trials:** every configuration of the same rules run on the same symbol, kept in the app's database across
  sessions: each backtest, research variation, sweep point, walk-forward point, luck run, watchlist run, idea and
  leaderboard point. Running one configuration again does not add a trial. Practice does not count.
- "The same rules" means the strategy with its numbers taken out: a changed number is another trial of the same
  rules, a rule added or removed starts a new count. The dates and the costs are not part of it.
- **Deflated Sharpe:** the probability that the Sharpe ratio is above what the best of that many tries would reach
  by luck alone, given the spread of their Sharpes and the skew and fat tails of the returns. At 95 % and above,
  luck alone is unlikely; below it, the tab warns.
- It is strict on purpose: windows that overlap count as separate tries, so a modest Sharpe after many tries reads
  as luck. More in [Backtesting honestly](learn:backtesting-honestly#overfitting).

### Across the watchlist

**Run on watchlist** runs the strategy on every symbol of the watchlist that is open (up to 200), each once:

- **Risk parity: volatility % a year** (10): the target of the risk-parity portfolio.
- **Run on watchlist:** runs it and opens three tabs.
  - **Symbols:** each symbol's net annual return, total return, max drawdown, Sharpe, trades, win rate,
    buy-and-hold and Deflated Sharpe; click a heading to sort by it. Symbols that could not run are listed with
    the reason.
  - **All symbols together** and **Sectors:** below.
- **With the forecast's P(up) (seconds a symbol)** and **Screen:** see [The screener](#the-screener).

### All symbols together

The symbols share one capital: when one enters while flat, the portfolio gives it a share of the equity (never more
than the cash), which follows its trade and comes back as cash when it is flat again. **Weighting:**

- **Equal weight:** a share of 1 / N each.
- **Risk parity:** the target volatility over N times the symbol's forecast volatility, as if the symbols moved
  together (a conservative size).

An entry with no cash left, or no forecast, is skipped and counted. The benchmark is buy-and-hold of the same
symbols with an equal share each. Idle cash earns Settings › Calculations' rate, in its own row (**Interest on idle
cash**).

### By sector

![A watchlist run split by sector](img/watchlist-sectors.png)

**Sectors** splits the same portfolio by the symbols' sectors in the universe (the 11 sector ETFs' groups, Tel Aviv
35, and **No sector** for the rest):

- **Share of the portfolio:** what each sector's symbols added to the portfolio's return; the shares add up to it.
- Click a sector to see **its own portfolio**: its stocks alone on the whole capital, against its ETF (or the TA35
  index) bought and held, when that ETF is in the watchlist and ran; otherwise against its stocks bought and held.
- A sector's Sharpe or drawdown inside the portfolio is not computed: only the additive numbers are split.

### The screener

**Screen** looks at each symbol's last closed bar and shows, in the watchlist's order (it does not rank):

- the signals firing on that bar, the last entry signal and how many bars ago it fired;
- the [regime](learn:market-regime) and the volatility percentile (the share of the last 252 decision bars that
  were not more volatile: a year on daily bars, much less on intraday ones);
- with **With the forecast's P(up)**, the forecast's probability that the next close is higher (seconds a symbol).

Filters: **Regime**, **Volatility pct. from** / **to**, **P(up) at least** (with the forecast) and **Signals only**.
A symbol's name opens it on the chart with the strategy's signals. A signal is not a trade: the cap or a held
position could have blocked it.

## The leaderboard

![A profile's leaderboard](img/leaderboard.png)

The **Leaderboard** walks a profile's families of rules forward on several symbols at once and ranks them by how
they did out of sample, after correcting for every try.

- **Profile:** the leaderboard to show: Day, Swing, Position or Long-term, the profile the Agents tabs show too (a pick
  of the tab's **trader profile** sets it as well); or **Portfolio**, one account of many assets
  ([The Portfolio board](#the-portfolio-board)).
- **Families:** built in per profile (Position: moving-average trend, channel breakout, pullback in a trend,
  forecast, and the pullback by a limit and the breakout by a stop; Long-term, Swing and Day have their own), each
  walked **long only** and **long and short**, and **short only** too when **Short only too** is on (a family
  with a short side). In a "by a limit" family the limit's distance under the close is one
  of the numbers walked (0 is a market order), so each distance is a trial too.
- **Symbols** (up to 20; ten large US names at first) and **Fill with a ready list**: **Diversified ETFs** (20 funds of
  US and foreign stocks, bonds, gold, commodities, real estate and the sectors), or a sector's stocks.
- **What the models are for:** chosen before the run, and every row is judged by it, on one account that holds all the
  run's symbols in equal parts, against holding the same symbols:
  - **Beats the index** (at first): the account returns more a year than holding;
  - **Cuts risk:** a better Sharpe than holding, and a deepest fall of at most half of holding's (the share is
    Settings › Calculations' **Cuts risk: fall against holding's**). Such a model is not expected to beat holding.
- **Commission %**, **Slippage, bps**, **Borrow %, a year**, **In sample, years** and **Out of sample, years:**
  the run's choices (per profile at first: Day 0.25 and 1/12 years, Swing 1 and 0.25, Position 4 and 1,
  Long-term 10 and 3). **Defaults** restores them.
- **Short only too:** walks each family short only as a third side. Its configurations are trials as well: every
  row of the profile is then deflated by more of them, so a confident row is rarer.
- **Run** (or **Resume**) starts the run in the background, one profile at a time; **Stop** stops it after the current
  window. Each family is kept as it finishes. While it runs, the top bar shows a **Leaderboard** chip with its share
  done, on every view; a click comes back here
  ([The right end of the toolbar](learn:guide-chart#the-right-end-of-the-toolbar)).
- **How the leaderboard ranks** (the "?" beside the heading): the method in short, with a link to why it is so
  strict. In full:
- **How a row is made:** the last 30 % (Settings › Calculations' **Held out**) of the symbols' common history (from
  one date for all) is a **holdout**.
  Before it, in each window, every point of the family trades each symbol's in-sample bars, and the point with the
  best median in-sample Sharpe trades every symbol's next span: one set of numbers for all symbols. The last
  window's point is the **final model**.
- **The rank:** the median over the symbols of the out-of-sample Deflated Sharpe, deflated by every configuration
  of every family of the profile ever tried on that symbol. A row with fewer than 30 (Settings › Calculations)
  out-of-sample trades in all stays unranked, with a note. **Passes** says whether its account does out of sample what
  the models are for. (A run from before the choice, and the rows read on one sector, show **Beat** instead: the
  symbols where the row beat buy-and-hold.)
  **Survives** counts the symbols where it survives the run's rows on that symbol as one family against
  buy-and-hold (QB3, Settings › Quant's **Family of strategies**; the excess is each day's, from the out-of-sample
  walk); a row's detail says it per symbol in words, with its q and p, and **Tests on each symbol's family** under
  the rows gives each family's survivors, discoveries and SPA p-values. A run made with other family settings
  than Settings › Quant's now says so, and **Run** then tests the same rows again from their kept returns, walking
  nothing. A saved model's ticket marks **Its family** from it (a mark, not a filter).
- **Leaderboard rows:** click a row to open its detail under it (its symbols and its holdout), one row at a time;
  the top row is open at first, and a click on the open row closes it. The top row is run on the holdout, as is any
  row you save.
- **The account against holding,** in the detail: the return a year, the same after tax, the Sharpe and the deepest
  fall, out of sample and on the holdout. **After tax** is an estimate for information and judges nothing: 25 % of
  each year's gains and interest, losses carried forward, while holding pays once, when it is sold at the end. A rule
  that trades pays earlier, so the tax costs it more.
- **When the symbols joined,** under it: each symbol has an equal part of the money from the first day, and trades once it
  has enough history. Until then its part waits in cash, in the model's account and in holding alike. When half of them
  joined more than a month after the first, a line says on which day: the years before it say less about the model.
- **Robust,** in the rows, and **Check robustness,** in the detail: how many of six tests the row passed
  ([The robustness check](#the-robustness-check)).
- **Fell before,** under a row's name: this rule already failed in an earlier run, or in a paper account you retired;
  hover it for the reason, and see all of them in [the failure log](learn:guide-agents#the-failure-log).
- **Save as vN:** saves the final model as the strategy "<Profile> — vN · <side>" (long only, long+short, or short
  only). When its account does what the models are for both out of sample and on the holdout, a model that cuts risk
  ends with "· cuts risk"; when it does not, the name says "(does not beat buy-and-hold)" or "(does not cut risk)".
  Then "Saved as “<name>”." and three buttons:
  - **See its recommendations:** Agents › [Recommendations](learn:guide-agents#recommendations) on that model and
    its profile;
  - **Start an account:** Agents › Accounts with [Start an account](learn:guide-agents#starting-an-account) open on
    that model. Disabled, with its reason under it and as its tooltip, when the model does not do what it is for or
    the profile already has a live account;
  - **Open in the tab:** loads it in the Strategy tab.
- **Read the rows on:** re-reads the rows on one sector's symbols, without running again.
- **Download CSV:** the rows as read (on the sector too) as a [CSV file](learn:guide-chart#csv-files).
- **Saved models:** under the rows, a link for each of the profile's saved models; a click loads it in the
  Strategy tab.
- **Claude's families** (with Claude): **Families** (1 to 3), **Model**, **Effort**, **Looking for (optional)**
  and **Ask Claude for families** add families of Claude's for the next run; Claude sees no data and no results.
  **Remove** deletes one and asks why (its tries stay counted, and the reason goes into the failure log).
- **The research agent's families:** a proposal sent here with [Test as a
  strategy](learn:guide-agents#research-agent) is listed beside Claude's, marked "Research agent", and walked with the rest.
- Day and Swing need the intraday history of the [backfill](learn:guide-data#the-backfill).

### The Portfolio board

![One account of many assets, three ways beside each other](img/leaderboard-portfolio.png)

**Portfolio** runs one account over many assets instead of a rule on each symbol: at the end of every period it holds
each asset by the share of its **trend times** whose return is above cash, 0 to 1, gives the calmer ones more, and keeps
the rest in cash at Settings › Calculations' rate. The formulas and an example: [A trend
portfolio](learn:trend-portfolio).

- **Three ways, three rows:**
  - **Fixed:** 1, 3, 6 and 12 months, every month. It reads none of the choices below.
  - **Search:** chooses how many times, which and how often to trade, again in every window, by the years before it.
  - **Average:** every choice at once, an equal part of the account for each rhythm.
- **Symbols** (2 to 40; the 20 Diversified ETFs at first), all in one currency and with the same trading days: one that
  differs is left out, with the reason. An asset joins when it has a year of bars.
- **What the models are for:** as on the other boards, **Cuts risk** at first.
- **Trend times to choose from, trading days:** up to eight, each 2 to 504; the line under the field says them in weeks
  and months.
- **How often it may trade:** **Every day**, **Every week**, **Every two weeks**, **Every month** and **Every quarter**.
  A day's rhythm is off at first: it trades many times more, and the costs eat the difference.
- **Times together, at most** (1 to 4), **Commission %**, **Slippage, bps**, **In sample, years** and **Out of sample,
  years** (5 and 1 at first). **Defaults** puts them back. A larger choice makes **Search**'s Deflated Sharpe stricter,
  and a time above 252 starts all three rows later, when it can be read.
- **Run** and **Stop:** some seconds, in the background like the other boards, one at a time with them. A stopped run
  starts from the beginning.
- **Portfolio rows:** ranked by the Deflated Sharpe; **Passes** and **The account against holding** as on the other
  boards. The top row alone is run on the holdout. A row's detail also says how much of the account was in the assets,
  how much it traded, a 60% SPY and 40% IEF portfolio over the same days (for information), **Its shares at the close
  of** its last decision, and, for **Search**, **What it chose in each window**.
- **Download CSV:** the three rows as a [CSV file](learn:guide-chart#csv-files).
- **Open a paper account,** in a row's detail: trades the row on paper from the next session, as this run left it
  ([A trend portfolio](learn:guide-agents#a-trend-portfolio)). The portfolio is not saved as a model.

### The robustness check

![The six tests of a row](img/leaderboard-robustness.png)

**Check robustness,** in the detail of any row of any board, trades the row's account again with one thing changed at a
time, on the days before the holdout, and says how much of its Sharpe is left:

| Test | What changes |
|---|---|
| **Costs doubled** | every cost is twice as large |
| **A bar late** | every order goes out one bar later |
| **Its numbers moved** | each number it chose, by 10, 25 and 50 % down and up |
| **A later start** | the windows start later, by a quarter, a half and three quarters of one; on Portfolio, the days it trades on |
| **Without its best part** | the best quarter of the days is taken out |
| **Against shuffled prices** | the days in another order: is it better than 95 % of 50 such histories? |

- A test **passes** when at least half of the Sharpe is left (Settings › Calculations' **Robustness check: Sharpe
  left**; the middle run, when a test has several). **Role kept** counts the runs whose account still does what the
  models are for.
- A test that cannot run on the row says why and is not counted: Day and Swing have no shuffled prices, and neither has
  a board with a symbol that stopped trading.
- When older bars were added after the board ran, the check asks to run the board again first.
- It takes seconds to minutes, in the background: the top bar shows a **Robustness check** chip, and **Stop the check**
  ends it. **Check robustness again** replaces the last one.
- Nothing is chosen again (except **A later start** on a profile's board: each moved window chooses its own numbers), the
  moved numbers are not named and no try is counted: it is a check, not a search for better numbers.
- The result is kept with the row and with the models saved from it: before a paper account starts on a model that was
  not checked, or failed a test, [a warning](learn:guide-agents#starting-an-account) has to be ticked.

## Ideas

The **Ideas** section asks Claude for strategies toward a goal and tests each one on bars Claude never saw.

- **Your goal**, **Model**, **Effort**, **Number of ideas** (3, 4 or 5) and **From "<strategy>"** (start from the tab's
  strategy); **Propose ideas** sends them.
- The run's history is split once: the first 70 % of its bars are in sample, the rest (Settings › Calculations'
  **Held out**) out of sample. Claude sees
  the goal, the profile, the interval and the in-sample numbers of buy-and-hold and of the starting strategy: no
  symbol, no dates, nothing out of sample.
- Each idea is run on both parts and kept as a card, **Idea: <name>**, with warnings (fewer than 5 trades out of
  sample, an out-of-sample return under half the in-sample one, or under buy-and-hold) and the number of ideas
  tried for that goal and symbol.
- On a card: **Results** (the whole range, the split marked), **Show on chart** (puts it in the tab), **Research
  deeper (in sample)** (puts it in the tab with **To** before the split), **Walk-forward** (3 years in, 1 out)
  and **Delete idea** (hides it; it stays counted).
- The best points of a sweep and a walk-forward are kept here too.
- Every request reuses the same out-of-sample part: the more ideas you look at, the less it is out of sample.

## Replay and practice

- **A backtest during a replay:** with [Bar replay](learn:guide-chart#bar-replay) on the run's symbol and
  interval, the results follow the replay's bar, as if the data ended there. Such a run is not a trial.
- **Practice** (on the replay's toolbar, with a strategy in the tab): trade by hand from the replay's bar.
  - **Buy**, **Sell** and **Close:** an order on the current bar, filled at the next bar's open. Buy is off while
    long, Sell while short.
  - **Stop %:** a stop for the next buy or sell, as a percent from its fill.
  - **Your practice:** your result so far, against buy-and-hold; the strategy stays hidden.
  - **End practice:** shows you, the tab's strategy and buy-and-hold over the same bars, at the tab's capital,
    size and costs, and keeps the session.
- **Practice sessions:** **Show** a kept session again, or **Delete** it. Practice is not counted among the
  trials.
- More in [Lookahead and replay](learn:lookahead-and-replay).

## What a backtest does not tell you

- **The future.** Every number is a description of one past path. A rule that worked on it may have fitted that
  path's noise; Evaluate and the leaderboard reduce that risk, they do not remove it.
- **Survivorship.** The symbols are today's: companies that were delisted, merged or went bankrupt are not in the
  universe, and nothing corrects for it. A rule tested on today's winners looks better than it was. See
  [Survivorship](learn:backtesting-honestly#survivorship).
- **Overfitting across structures.** The trial count covers the numbers of one set of rules on one symbol. Trying
  another rule, another date range, other costs or another symbol starts or skips the count: only you know how many
  things you tried.
- **The market's reaction.** No partial fills, no volume limit, no market impact beyond the slippage you set; shorts
  can always be borrowed, at the borrow cost only.
- **Dividends** are inside the adjusted prices, not paid as cash; the adjusted levels of old bars depend on
  dividends paid after them.
- **The order inside a bar.** Bars do not show the path inside them, so the worse reading is taken: when a stop
  and a target are both inside one bar, the stop is assumed first; a limit touched but not traded through fills
  nothing; on the bar an order filled inside, a target counts only where the path after the entry must reach it.
- **Small samples.** A handful of trades, or a luck check of 50 copies (a 2 % resolution), says little. The tools
  warn under 5 out-of-sample trades (30 on the leaderboard); they cannot add trades.
- **Costs you did not set.** The defaults are a 0.05 % commission and no slippage: set yours, and read the costs
  table of Research.
- More in [Backtesting honestly](learn:backtesting-honestly).

## How the engine works

What the engine does with a strategy's signals, the same in a backtest, Evaluate, the leaderboard and the Agents
view.

### How orders fill

- A signal is read at the close of a bar; by default its order is a market order that fills at the **next bar's
  open**. Calendar rules may fill at the same bar's open or close (see [The rule editor](#the-rule-editor)).
- **An entry order.** A strategy may instead enter with a **limit**, a **stop**, a **stop-limit**, or a limit for
  the next session's opening or closing auction (daily and weekly bars only), priced from the signal bar's close or
  an indicator's output, and valid for the day, a number of bars, or until cancelled. The tab does not edit it
  yet: a leaderboard model can carry one, and the rule editor keeps it when you edit the rules. A limit fills only
  when the bar trades **through** its price (a touch fills nothing), at the open when the bar opens beyond it, and
  pays no slippage or spread; a stop fills at its price, or at the open when the bar gaps through it, and pays both.
  A new entry of the same side replaces the waiting order at the new close's price; the other side's entry, the
  side's own exit signal and, on the Day profile, the session's last minutes cancel it; an order that outlives its
  time in force expires.
- One position at a time, entered only when flat: no adding to a position, no leverage, never more than the
  equity. Idle cash earns Settings › Calculations' rate (2 % a year at first).
- Stops, targets and trailing stops fill inside a bar at their level, or at the open when the bar opened beyond
  it. When a stop and a target are both inside one bar, the stop is assumed first.
- A fill moves against you by the slippage and the costs below. With **Auction fills** on, a fill at a session's
  open or close takes the official auction price (see [Auctions](learn:guide-data#auctions-and-halts)).
- Nothing fills during a recorded trading halt; the fill moves to the first bar after it.
- If the equity falls to zero or below (a short that gaps through its stop can lose more than the capital), the
  position is closed and the run stops trading.
- A position still open at the last bar is closed there at the close, with its costs, and flagged.

### Exits and closes

A position ends at the first of:

- **its exit signal** or **the time stop** (bars held): at the next open;
- **a stop**, **a target** or **a trailing stop** (a percent of the fill price, or a multiple of the ATR of the bar
  before the fill; a trailing stop moves after each bar); a strategy may also move its stop to the entry price once
  a gain is reached (a break-even stop) or close part of the position at a first target and the rest at a second;
- **the other side's entry**, when the strategy exits on it (the default). The engine then **reverses**,
  **closes** or **holds**, whichever earned most over the earlier opposite entries whose window (the profile's
  12, 70, 20 or 12 bars) has ended; until five such windows have ended, it reverses. The notes count the three;
- **the Day profile's session end**: at the close of the session's last bar, and at the next session's open after
  an early close it did not know of;
- **the last bar**.

When both entries fire on one bar while flat, the side whose closed trades earned more takes it, once each side has
five closed trades; before that, neither. In a position, both entries on one bar cancel out.

The notes (in the results panel's **Performance**) also give a **hindsight ceiling**: the same run with every one
of those decisions taken by its own future. It is a ceiling no rule can reach, not a result.

### How the numbers are computed

Every number is net of costs, from the equity at each close. The Sharpe ratio is the mean bar return above the
risk-free rate over its standard deviation, times the square root of the bars a year. Idle cash earns that rate:
2 % a year at first, so between two closes $\Delta t$ years apart it grows by $1.02^{\Delta t} - 1$. The money of a
short sale is not idle cash and earns nothing. A trade's own return holds no interest. [Settings ›
Calculations](learn:guide-settings#calculations) can set the rate, stop the interest, and set the bars a year and
the standard deviation; the results name what a run was computed with. The drawdown counts the capital as the first
peak. The win rate is the share of trades with a positive net return; the profit factor is the gains over the
losses; the exposure is the share of bars in a position.

With the commission alone, a long round trip from price $p$ to $q$ returns $(1-c)\,q/p - c - 1$.
