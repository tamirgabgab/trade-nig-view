# Sectors

The sectors side by side: their returns, a map of their members, relative strength, correlation, rotation,
breadth, each stock's residual against its sector, the optimal weights of a set against 1/N and event studies ("what happened after X?"). A sector here is its ETF (XLK, XLF, …) and the Tel Aviv 35 group is the TA35 index; the members (5 leading
US stocks per sector, 12 TA35 shares) are shown one by one and counted only in breadth. Like Markets, it reads the
daily bars already on disk and queues the missing ones for [the backfill](learn:guide-data#the-backfill).

![The Sectors view on its Rotation tab](img/research-rotation.png)

## Quant: where to start

The quant tools (Phase QB) ask one question each, in an order: which stocks to study, how they move together, whether
a weighting beats the plainest one, and whether a ranking of them predicts anything. Each line names the screen and
its guide section; the [Quant](learn:quant) learn page lists the math page of every step.

1. **Load the research universe:** Sectors › [Universe](learn:guide-research#universe), **Load**: the S&P 500's members
   since 2016, past members included, point in time. Every later step reads it, and its **Survivorship** line says
   how many past members have no bars (the share each result is biased by).
2. **See how they move together:** Sectors › [Relations](learn:guide-research#relations): the denoised correlation
   matrix, its clusters and a group's tree, each stock's correlation with its sector ETF against its own range, and a
   stock's factor exposure. Residuals (one stock against its sector ETF, the s-score) is the same idea for one
   stock: Sectors › [Residuals](learn:guide-research#residuals).
3. **Weigh a set against 1/N:** Sectors › [Portfolio](learn:guide-research#portfolio) for the closed-form weights
   and their risk, then Sectors › [ETF lab](learn:guide-research#etf-lab) for the constrained ones walked forward net
   of costs against 1/N and the ETF, with **Run every setting** as the family of trials.
4. **Rank the stocks:** Agents › [Ranking](learn:guide-agents#ranking): four features set in advance make one
   composite; only when its test passes does it rank the trading universe into candidates with DT11's odds, shown
   only.

The settings of every step are in [Settings › Quant](learn:guide-settings#quant), the false discovery rate's q and
method among them.

### Reading the verdicts

Every verdict is a word, never a colour alone, and each screen keeps its own words for its own test:

- **Passes**, **Fails** or **Not tested** (Agents › Ranking, each test row): Passes when its q is at or under the
  family's q; Not tested when there was nothing to test (too few stocks a day, too few days, or an IC with no spread),
  which is not a failure.
- **Survives the family** or **Does not survive the family** (a sweep, Luck and skill, the leaderboard, the ETF lab's
  Family columns): Romano-Wolf's StepM over every member tried, against buy-and-hold, 1/N or the ETF; **Not tested**
  when the member could not be tested. A survivor is a candidate to study, not a proven edge.
- **Beats 1/N**, **Does not beat 1/N** or **Not enough data** (Portfolio, ETF lab): on the Sharpe ratio walked
  forward, one history, no test; 1/N's own row reads **The benchmark**.
- **Beats the constant**, **Not shown better** or **Not tested** (the [Odds](learn:guide-indicators-and-analysis#odds)
  tab's sources): a source joins the stack only when it beats the base rate out of sample after the false discovery
  rate. Ranking says the same of its regime sources as **Kept**, **Weight 0** or **Left out**, and of a candidate's
  odds as **Beats**, **Does not beat** or **Not yet shown to beat** the base rate.
- **Break**, **Below its range**, **Inside** or **No range yet** (Relations): a break is below the stock's own range
  and past the false discovery rate over the scan; below its range is the same without the FDR.

**p and q.** A p-value is one test's chance of a result this strong by luck; with many tests some small p-values come
by luck alone. The q-value is the p-value adjusted for the family: a result with q ≤ 0.10 is a discovery at a false
discovery rate of 10%, so about one in ten of those discoveries is expected to be luck. **BH** (Benjamini-Hochberg,
the default) holds that rate for independent or positively related tests; **BY** (Benjamini-Yekutieli) holds it under
any dependence and is stricter, so fewer results pass. Settings › Quant picks the method and q for every screen at
once. More in [Tests on a family](learn:multiple-testing).

## Opening Sectors

- **Sectors:** the button in the top bar's **Views** group (Alt+Shift+3), or "Go to sectors" in the command
  palette. It opens on the **Returns** tab the first time, then on the tab you left.
- **Sector research:** the tabs **Returns**, **Map**, **Relative strength**, **Correlation**, **Rotation**,
  **Breadth**, then under **Quant** **Residuals**, **Portfolio**, **ETF lab**, **Relations** and **Universe**, and under
  **Studies** **Events** and **Agent** (a window narrower than 1280 px shows only the lines between the groups).
- **Returns** (the switch above the tabs' content): **Total return** (on adjusted closes, dividends reinvested, the
  default) or **Price return** (on closes). It applies to every tab except Breadth, Residuals, Portfolio, ETF lab, Relations, Universe, Events and Agent. Against an index (TA35) both
  sides are price returns whatever you choose, since an index pays no dividends.
- Each symbol's values are as of its own last bar, from its newest 1,200 daily bars (Relative strength reads the
  whole history). Tel Aviv can be a day ahead of New York.
- A click on a symbol's name charts it and switches to the Chart view; a right-click opens [its
  menu](learn:guide-chart#the-symbol-menu).

## Returns

The table **Returns by sector**: SPY (the market), then each sector's ETF and the TA35 row, over 1W, 1M, 3M, YTD,
1Y and 3Y.

- **▸ Sector** (a button before each group): shows or hides its members. A sector's name on the
  [Markets map](learn:guide-markets#the-sector-map) opens this tab with its row open and scrolled to.
- **A symbol:** charts it.
- Each cell is the return over the period, from the last bar at or before the period's start. Under it, the
  difference in percentage points against the row's reference, both taken on their common days: a sector against
  SPY, a member against its group's ETF, a TA35 share against TA35 (price returns on both sides). TA35 itself has no
  reference (another currency).
- **RS trend (63):** the button "Relative strength of XLK against SPY: ↑ +18.00%" is the trend of the relative
  strength line over its last 63 common sessions: a least-squares line through its logarithm, read as the change
  over the window. ↑ or ↓ beyond ±1 %, → within it. Click to open the Relative strength tab on that symbol.
- More in [Sector returns](learn:sector-returns).

## Map

The members as tiles, inside their sectors, as on [the Markets map](learn:guide-markets#the-sector-map).

- **Period:** 1W, 1M (the default), 3M, YTD, 1Y or 3Y, on the page's basis.
- **A tile:** charts the stock.
- The sector's title holds its ETF's return (TA35's for Tel Aviv). The sector names are plain text here.
- **see the sectors by their ETFs:** in the survivorship warning; opens Rotation on the sector ETFs.

## Relative strength

How a symbol did against a benchmark: $RS_t = 100 \cdot (P_t / B_t) / (P_0 / B_0)$ on their common days, 100 on
the first day shown.

- **Symbol:** any sector ETF, TA35 or member. The first sector's ETF by default.
- **Against:** **Its own reference** (a member against its group's ETF or index, anything else against SPY, the
  default), SPY, or any group's benchmark.
- **Range:** **1Y** (the default), **3Y**, **5Y** or **All**, counted back from SPY's last bar.
- **Trend over:** 21, 63 (the default) or 126 sessions, the same trend as the Returns tab's.
- When the two sides trade in different currencies, the shekel side is turned into dollars on each day's USD/ILS
  close: the line then carries the exchange rate's move too.
- The chart reads the value under the pointer; the dashed line is 100.
- More in [Relative strength](learn:relative-strength).

## Correlation

The Pearson correlation of daily log returns, over the last N sessions that every symbol of the set shares.

- **Set:** **The sector ETFs and the market** (SPY and the 11 ETFs, the default), or one group (its ETF or index and
  its members).
- **Window:** 21, 63 (the default), 126 or 252 sessions.
- **Add the other markets' indexes:** adds TA35 to the default set. With an index in the set every series is a
  price return.
- **Correlation matrix:** a cell such as "XLK and XLF: 0.04" is a button; click it to see that pair's correlation
  over time beside the matrix. Green is together, red apart; the diagonal is 1.
- A cell is empty when the window is not full or a series does not move.
- Tel Aviv and New York close hours apart, so a pair across them reads low: the page says so.
- More in [Correlation](learn:correlation).

## Rotation

Where each symbol stands against a benchmark and which way it is heading, with the relative price $R = P / B$:

$$X = 100 \cdot \frac{R}{\mathrm{EMA}_n(R)}, \qquad Y = 100 \cdot \frac{X}{\mathrm{EMA}_m(X)}$$

$X$ (relative strength) is above 100 when the relative price is above its own exponential average; $Y$ (relative
momentum) is above 100 when $X$ is rising. The four quadrants around (100, 100) are **leading** (both at or above),
**weakening** ($X$ above, $Y$ below), **lagging** (both below) and **improving** ($X$ below, $Y$ above). This is
ChartLab's own formula, not the published Relative Rotation Graph's, and its numbers are not comparable with it.

- **Set:** **The sector ETFs** against SPY (the default), a group's members against its ETF or index, or one of your
  watchlists, always against SPY (SPY itself is the centre). A symbol in another currency is taken to dollars first, so
  its move holds the exchange rate's too; the line under the map names it. One with no bars for more than 10 days has
  no point, and the table gives its last day.
- **Strength over:** $n$ = 21, 63 (the default) or 126 sessions. **Momentum over:** $m$ = 10, 21 (the default) or
  42 sessions.
- **In each symbol's own moves:** counts the distance from 100 in the symbol's own typical one-day moves against the
  benchmark, so a quiet fund and a wild stock compare: 102 is two such moves above. The quadrants do not change.
- Each symbol has a trail of 8 points, 5 sessions apart, ending at its last bar. With more than 25 symbols
  only the one you point at or follow shows its trail.
- **Replay the trail:** **Play** walks the trail day by day (**Pause** stops it); **Day of the trail** jumps to a
  day. It stops at the last day.
- **A symbol** in the table **Rotation by symbol**: follows it on the chart (click again to stop). A click on a
  head in the chart follows it too.
- More in [Sector rotation](learn:sector-rotation); the same two numbers under a chart are the indicator
  [Rotation](learn:relative-rotation).

## Breadth

How many members are above their own averages, and the advance/decline line.

- **Members of:** **Every US sector (all the stocks)**: the 55 US stocks (the default; the Tel Aviv shares are not
  in it), or one group.
- **Range:** **1Y** (the default), **2Y** or **3Y**, back from the group's last session.
- The upper chart: the share of members whose close is above its own 50-day (solid) and 200-day (dashed) simple
  average. The lower chart: the advance/decline line, the running sum of members up less members down, from 0.
- Breadth uses closes, not adjusted closes, and counts only the days on which at least half the members traded. In
  a group of 5 the share moves in steps of 20.
- **see the sectors by their ETFs:** opens Rotation on the sector ETFs.
- More in [Market breadth](learn:market-breadth).

## Residuals

What part of each US stock's move its market and its sector do not explain, and how far that part is from its own
mean (QB1).

![Sectors › Residuals with JPM's s-score open](img/research-residuals.png)

- Each row is a US stock with a sector ETF: its daily dividend-adjusted log returns over the last **Regression
  window** days (60 at first) regressed on SPY and on its sector ETF with SPY taken out of it. The columns: the
  **ETF**, **β market** (the whole market beta), **β sector** (the sector's own part), **R²**, the residual's
  volatility a year, the **Half-life** of its mean reversion in days, **κ/yr** (its speed) and the **s-score**.
- **s-score:** how many of its own standard deviations the residual's running sum is from its mean. It shows only
  when the half-life is inside Settings › Quant's band (2 to 30 days at first); outside it the residual does not
  revert fast enough to score, and the cell is "—". A stock beyond the **Candidate beyond |s|** level (1.25) is
  bold. A low s-score is not a buy signal by itself: the residual may keep drifting.
- **A stock's name** (a button): shows its s-score bar by bar and its cumulative residual return under the table;
  a second click hides them.
- The same s-score is the indicator **Residual Mean Reversion (s-score)**, a source of the Trade plan's Odds tab
  and the backtest family **Residual mean reversion** (its short side in backtests only).
- **see the sectors by their ETFs:** opens Rotation on the sector ETFs.
- More in [Residual mean reversion](learn:residual-mean-reversion).

## Portfolio

How six ways of splitting money over a set would have done, in sample and walked forward against 1/N, and where each
one's risk sits (QB2a).

![Sectors › Portfolio on the sector ETFs and the market](img/research-portfolio.png)

- **Set:** **The sector ETFs and the market** (the default) or one group (its benchmark and members); **Add the other
  markets' indexes** adds TA35 to the default set. A set that mixes Tel Aviv and New York uses weekly returns, and
  the tab says so; TA35 is then in dollars (each day at the ₪/$ rate published before it, Settings › Market data's
  source), as the ETFs are. The Tel Aviv 35 group is its shares alone: TA35 is a price index (no dividends) and the
  shares are on dividend-adjusted closes, so it is left out.
- **VaR level:** **95%** (the default) or **99%**.
- **The chart:** the in-sample efficient frontier (the least volatility for each return, a year) and the six
  portfolios on it or under it: **1/N**, **Minimum variance**, **Mean-variance** (Settings › Quant's risk aversion),
  **Tangency** (the highest Sharpe ratio; undefined when the minimum variance's mean is not above zero), **Equal risk
  (ERC)** and **Hierarchical (HRP)**.
- **The table Portfolios against 1/N:** each one's return, volatility and Sharpe ratio a year **In sample**, then
  **Walked forward, gross of costs** (estimated on the window before each month and rebalanced to those weights every day of that month) with
  **Against 1/N**: **Beats 1/N** or **Does not beat 1/N** on the Sharpe ratio; the line above the table names the
  methods that did and counts those that did not. Then the **VaR** and **ES** a day (a week), **Normal** and
  **Filtered historical**.
- **A portfolio's name** (a button): shows its weights and each holding's part of the VaR and the ES under the table;
  the parts add up to the portfolio's (Minimum variance at first).
- The note under the tables: the covariance (Settings › Quant), its shrinkage and condition number, the mean
  (Bayes-Stein's pull or the sample's) and tangency's Sharpe ratio before and after its bias.
- **The table Constrained portfolios against 1/N** (QB2b), under the heading **Under constraints, net of costs**:
  **1/N**, **Long-only, capped** (minimum variance or the optimum with each weight at most the cap), **L1 limit**
  (the sum of the weights' sizes at most the limit: 1 is long-only, 1.6 a 130/30 book), **L2 (ridge)**,
  **Turnover cost** and **Least MAD** (the least mean absolute deviation). Each one's return, volatility and Sharpe
  ratio **In sample** and its **Holdings** (1/Σw², the effective number of symbols held), then **Walked forward, net
  of costs**: re-estimated each month, the weights drifting between, paying Settings › Backtests' commission and
  slippage on each trade and 1% a year to borrow the short legs; its **Turnover/yr**, **Costs/yr** and **Against
  1/N** in words (**Not enough data** when a Sharpe ratio is missing). A book whose value reaches zero is marked
  **Ruined**: −100% that day, flat after. Least MAD walks only in the ETF lab's Every
  setting (**In the ETF lab**). The table under it lists each one's weights.
- **Warnings:** **In sample** always; **Unstable** when the covariance's condition number is above 10,000; the
  survivorship warning for a group's members.
- Settings › [Quant](learn:guide-settings#quant) sets the window, the covariance, EWMA's λ, the risk aversion, the
  mean and the constraints. Candidates to study, not a recommendation to buy. More in [Portfolio
  optimization](learn:portfolio-optimization) and [Constrained portfolios](learn:constrained-portfolios).

## ETF lab

An ETF against the best portfolio of its own members, walked forward net of costs (QB2b).

![Sectors › ETF lab on SPY against the sector ETFs](img/research-etf-lab.png)

- **Set:** **SPY against the sector ETFs** (the default, or the first set the universe has), each sector's ETF against its stocks and QQQ against its
  members in the universe; a set shows when its ETF and two members are in the universe. There is no TA35 set: the
  index is its price only and the shares earn their dividends, so they would beat it by the dividends alone.
- **Paper only** always, and **Survivorship** on every set but the sector ETFs against SPY: the members are today's,
  so their past looks better than it was, and they are only a part of the ETF.
- **The line above the table** names the methods that beat 1/N's Sharpe ratio net of costs, counts those that do
  not, and says which beat the ETF.
- **The table of methods:** the ETF over the same days, then **1/N**, **Minimum variance**, **Mean-variance**,
  **Long-only, capped**, **L1 limit**, **L2 (ridge)**, **Turnover cost**, **Least MAD** and **Style replica** (the
  ETF's style weights held as a book), each on Settings › Quant's settings over the last three years: return, volatility and Sharpe ratio a
  year, the **Deflated** Sharpe over the ETF's trials so far, the **Tracking error** against the ETF, the **Active
  share** against its style weights, **Turnover/yr**, **Costs/yr**, **Holdings**, and **Against 1/N** and **Against**
  the ETF in words. Costs, borrow and **Ruined** as in the Portfolio tab. The deflated Sharpe needs a run of
  **Every setting** with the same settings (its variance is that run's Sharpe ratios over the same days); until
  then a note under the table says so.
- **Style analysis and implied returns:** the long-only mix of the members closest to the ETF's returns (Sharpe
  1992), its R² (how much of the ETF they explain; below 0 they explain less than their average would), and the
  returns λΣw under which those weights are the optimum, beside the window's mean.
- **Every setting:** **Run every setting** walks each method on windows of 126, 252 and 504 days and, where it reads
  one, λ of 1, 3, 10 and ∞, all from the same day over up to ten years, in the background with its progress and
  **Cancel**. Each one is a trial of the ETF, so the deflated Sharpe counts them all; the table keeps the last run of
  the set with its date, and **Other settings** says when it ran with settings other than Settings › Quant's now.
  **Family vs 1/N** and **Family vs** the ETF test all the settings as one family against each benchmark (QB3,
  Settings › Quant's **Family of strategies**): **Survives the family**, **Does not survive the family** or **Not
  tested**, in words with the q and p, and under the table each family's survivors, discoveries and SPA p-values.
- Candidates to study, not a recommendation to buy. More in [Constrained portfolios](learn:constrained-portfolios).

## Relations

The research universe's relationships (QB5): which stocks move together, how they cluster, which stock has stopped
moving with its sector, and a stock's factor exposure. Everything is read from one stored run.

![Sectors › Relations after a run on the test data](img/research-relations.png)

- **Recompute:** runs it again in the background (a worker process), with its progress and **Cancel**. It also runs by
  itself after each session closes and when Settings › Quant's **Relationships** change; opening the tab while that
  run goes shows its progress. The line beside the button says when it was computed and on which day's bars; a note
  says when Settings › Quant changed since. Before the first run the page says it is not computed yet, with
  **Recompute** under the line.
- **The facts:** the stocks in the matrix (the members of the S&P 500 on its last day, point in time, plus the trading
  universe's US stocks, each with a bar on at least 95% of the window's trading days, and for residuals of the regression's days
  before it too), the matrix (returns, or residuals from Settings ›
  Quant's regression window, over the matrix window,
  and the eigenvalues above Marchenko-Pastur's λ+: the clusters' count), the breaks found, the share of the last
  year's days inside their own range (near the coverage aimed at: the ranges are honest), and the stocks left out
  with the reason.
- **The map:** **Group** picks the trading universe's stocks, a watchlist, a sector or a cluster; the map is the
  group's minimum spanning tree, each stock a dot in its sector's colour, wider lines for higher correlations. A
  group larger than Settings › Quant's **Map nodes** (50) keeps its most connected stocks. A click on a dot shows the
  stock below.
- **Clusters:** each cluster's stocks, their mean correlation and their main sectors; a cluster's name maps it.
- **Correlation breaks:** every stock's correlation with its sector ETF over the break window (63 days), the lower
  bound of its own range (one-sided, 95%, from its last 756 days), its p and q (the family's FDR over every stock:
  Benjamini-Hochberg, or Benjamini-Yekutieli when Settings › Quant says so), and its state: **Break** (below the range
  and past the FDR), **Below its range** (not past it), **Inside** or **No range yet** (under 126 days of its own, or no correlation today: a bar missing in
  the break window or on the run's last day). Breaks first; a click on a row shows the stock.
- **The stock:** its rolling correlation with its ETF against its range's lower bound over the last year, and its
  **factor exposure** over Settings › Quant's factor window (as in a backtest, below).
- A break says a stock moves apart from its sector, not which way it goes next: candidates to study, not trades. An
  alert can watch a watchlist for new breaks ([Alerts](learn:guide-chart#alerts)). More in
  [Relationships](learn:relationships) and [Factor exposure](learn:factor-exposure).

## Universe

The research universe (QB4): every stock that was in the S&P 500 at any time since Settings › Quant's **Daily bars
from** year (2016 at first), today's members and the past ones, with the days each was in the index, and the US ETFs
of the trading universe. It holds daily bars only, for the research runs that read the whole index; the chart, the
watchlists and the scans keep their own symbols. The membership comes from the open
[fja05680/sp500](https://github.com/fja05680/sp500) list (built from Wikipedia); `scripts\research-universe.ps1`
refreshes it on your machine, with Alpaca's renamed tickers when its keys are in `.env`.

- **Load:** nothing downloads before it. It queues every member's daily bars in [the
  backfill](learn:guide-data#the-backfill), behind the chart's and the trading universe's: today's members first, one
  sector at a time in turn, so a partial load is balanced, then the past members. A member no provider serves comes
  from Alpaca's adjusted daily bars when its keys are set. Once loaded, the backfill reads each member of the index again
  after every NYSE close (a past member once: its bars before it left do not change), also while the app stays open, so a Recompute soon after the close may wait a few minutes for the
  members' new day. While it loads, a line in the button's place counts the members loaded and still queued.
- **The facts:** the members (today's and past), the ones loaded, the ones from Alpaca, the missing, the ones failing
  (a provider error: tried again later, an hour apart at most), the ETFs loaded and the date the membership file is as
  of.
- **Today's members by sector:** today's members by their GICS sector, with the past members on a row of their own
  (**Past members, or no sector**): the file has no sector for them.
- **Missing members:** each with the reason: no provider has its bars, or its bars cover less than 90% of its days in
  the index (the ticker may now be another company's). A missing member is asked for again only when the membership
  file, Settings › Quant's first year or Alpaca's keys change.
- **Survivorship:** a past member without bars is left out of every result over the universe; once the load ends the
  warning gives the share of the past members that are missing. A company that went bankrupt or was bought often has
  no bars left anywhere, so the more are missing, the better the past looks.

## Events

The first research (NT5): "what happened after X?". X is a condition, a time window, a window around a calendar
event, or several of them together; the tab counts each time X turned true on a set of symbols and what followed,
net of costs, against the same symbols' other bars and against random times.

![Sectors › Events: Mondays on AAPL on the test data, each horizon's numbers](img/research-events.png)

- **Title:** the study's name, in the saved list and in a watcher made from it.
- **Set:** **Symbols** (one or several, with **Fill from a group** to take a sector's members), a watchlist, the
  trading universe, or the research universe (daily bars only; its members point in time: a stock counts only on the
  days it was in the S&P 500, and **Survivorship** under the answer gives the share of past members missing).
- **Bars:** 1D, 1h or 5m. **Side:** long or short; a hit is a net return above 0 on that side.
- **X: the condition:** the screener's groups (rows, AND/OR/XOR, NT3's expressions, LK7's gates and **until**), as a watcher reads them on
  closed bars: the daily fields on 1D only, and none of the indicators that read later bars. An occurrence is a bar
  where X turns true (an edge, a watcher's **every turn**), not each bar it stays true.
- **The time window:** **Weekdays**, **Months** and, on 1h and 5m bars, **Hours** (the exchange's time); none picked
  allows any.
- **Around an event:** earnings, a dividend's ex-date, a market holiday, an early close or a Bank of Israel rate
  decision, with **From bar** and **To bar** (−20 to 20). Bar 0 is the first bar that closes after the event was known:
  earnings before the open on that day's bar, after the close on the next; a holiday, an early close and a rate
  decision are published in advance, so only they may start before 0. The calendar is read as it is today (LP1); a
  symbol whose calendar is still being read is counted under the answer.
- **Sweep:** with a row whose right side is a number, **Values** (2 to 10, "30, 40, 50") runs one variant per value (a value past the row's
  **until** is refused);
  every variant and horizon is one test of the family.
- **Run the study:** a background job with its progress and **Cancel**. The same inputs on the same bars answer from
  the cache. The horizons (in bars) and the least occurrences a horizon needs are Settings › Quant's
  [Event studies](learn:guide-settings#quant); the costs are the backtests' (Settings › Backtests), with the spread as
  the follow-ups measure it (NT4). Prices are adjusted for dividends on every set. A symbol that fails is left out
  with its reason; the run goes on.
- **The answer:** the symbols studied, the occurrences, the costs, the tests (the FDR's family, the bootstrap's draws
  and blocks, the conditions tried on this set so far) and the survivorship note. With a sweep, **Variant** picks the
  value shown.
- **Each horizon:** the occurrences counted (episodes: the next one counts only after the window of the last, as a
  follow-up's next trade does) and their dates, the mean net with its interval (a block bootstrap over dates, so
  occurrences on one day count as one cluster), the median, 5 to 95 %, the hit rate with its Wilson interval, the
  baseline (every other bar of the same symbols), the edge (each occurrence over its own symbol's baseline) with its interval, p and the FDR's q (marked
  significant when it passes), Newey-West's t on every occurrence, the matched random times (the mean, and the
  share of draws the study beats) and the mean best and worst along the way (MFE / MAE). Under the minimum a
  horizon says **Too few**.
- **By year and by regime:** at **Horizon**, each year's and each regime's (G1, at the occurrence) count, mean and hit
  rate: an edge that lives in one year is luck more often than not.
- **The average path:** the mean net return bar by bar after an occurrence, its 10 to 90 % band and the baseline.
- **Each symbol** (several only) and **Occurrences:** the newest 2,000, each with its entry (the next bar's open) and
  its net at each horizon (**open** while its window is not over); a click opens the chart at that bar.
- **Watch this:** makes the condition an NT2 watcher (every turn) on the same symbol or watchlist, with an NT4
  follow-up plan at **Horizon** and no stop or target; its record then shows against the study, and says when the edge
  may have decayed ([Follow-ups](learn:guide-chart#follow-ups)). Off, with the reason, for a window around an event,
  for symbols typed by name (save them as a watchlist first) and under the minimum.
- **Download CSV:** the summary (a row per variant and horizon) and the occurrences, at full precision.
- **Save as** and **Save the study:** keeps the answer by name (50 at most); **Saved studies** opens one with its
  question back in the form; **Delete the saved study** removes the one named.
- A study of the past, not a promise: each condition tried on a set is one more trial, and with enough of them one
  passes by chance. What followed a [state machine](learn:guide-chart#state-machines)'s states is measured the same way and
  counted among them. More in [Multiple testing](learn:multiple-testing).

## Agent

The research agent (NT7): it searches a closed space of conditions on a set, tests the best of them on the newest
bars the search never saw, and proposes the few that survive, each with the evidence for and against. It runs as a
background job in a process of its own, so the chart and the alerts carry on while it works. Paper research only: a
proposal is a condition to watch, never an order.

![Sectors › Agent: a run on the test data and its proposals](img/research-agent.png)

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
  tries. It also goes into the [failure log](learn:guide-agents#the-failure-log).
- **Nightly:** with Settings › Quant's **Run every night** on, the backend runs the agent once a day after the close on
  the **Nightly set**, and sends its new proposals to Telegram when **Telegram on new nightly proposals** is on.
- What the agent cannot do: it finds conditions that held on these bars, among a closed list; the more candidates a
  set has seen, the stricter the tests get, and a survivor can still be luck. More in
  [Multiple testing](learn:multiple-testing).

## Survivorship

The members are the leading stocks of 2026. A stock that led its sector in 2026 mostly rose to get there, so any
view of the members over past years looks better than the sector was; the sector ETFs held whatever their index
held at the time. The warning shows on Map, Breadth and Residuals always, on ETF lab for every set but the sector ETFs, on
Correlation, Rotation and Portfolio when a group is chosen, and on Markets from 1W on. Relations and Agents › Ranking
use the research universe (point in time, its past members included) and state their own limit: the share of past
members with no bars of their own, which Universe counts. Its button, **see the sectors by their ETFs**, leads to Rotation on the ETFs, which do
not have this bias. More in [Market breadth](learn:market-breadth#limits).

## What Sectors does not tell you

- **Weights.** Members count equally; tiles are the same size and breadth is a head count.
- **An index's breadth.** 55 or 12 chosen stocks are not the S&P 500 or the TA-35, and their membership is
  today's.
- **Intraday views.** Everything is on daily bars; there is no intraday breadth or correlation.
- **Cause.** A correlation says nothing about why two series move together or by how much.
- **The future.** A trend arrow is a slope fitted over past sessions; a quadrant is a convention, not a signal.
