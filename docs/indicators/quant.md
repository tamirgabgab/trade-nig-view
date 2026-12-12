# Quant: relationships, portfolio risk and ranking, page by page

Phase QB added the tools that look at many stocks at once: how a stock moves with its market and sector, how
stocks move together, what a portfolio of them risks, which signals survive a fair test, and a ranking across the
universe for the paper agent. Each tool has its own page; this one groups them by the question they answer, in the
order the work goes: the data first, then the relationships, the portfolio, the tests and the ranking. Everything
is paper only: ChartLab sends no order anywhere, a ranked stock is a candidate to study, and none of it is
investment advice.

## The data

| The question | Learn page | On the screen |
|---|---|---|
| Which stocks were in the S&P 500 on each day, and what is missing? | [The research universe](learn:research-universe) | [Universe](learn:guide-research#universe) |

## Relationships

| The question | Learn page | On the screen |
|---|---|---|
| How much of a stock's move is the market's and its sector's, and does the rest drift back? | [Residual mean reversion](learn:residual-mean-reversion) | [Residuals](learn:guide-research#residuals) |
| Which stocks move together, and whose relationship just broke? | [Relationships](learn:relationships) | [Relations](learn:guide-research#relations) |
| Is a stock's, a strategy's or a paper account's return mostly the market or a factor tilt? | [Factor exposure](learn:factor-exposure) | [Relations](learn:guide-research#relations) |
| A stock's beta, correlation and relative strength against a benchmark, on the chart | [Rolling beta](learn:beta-vs), [Rolling correlation](learn:corr-vs), [Relative strength](learn:rel-strength) | [Versus a benchmark](learn:guide-indicators-and-analysis#versus-a-benchmark) |

## Portfolio risk

| The question | Learn page | On the screen |
|---|---|---|
| Which weights, and how much does each position add to the risk? | [Portfolio optimization](learn:portfolio-optimization) | [Portfolio](learn:guide-research#portfolio) |
| Weights an account can hold (long-only, a cap, costs), and would the optimum have beaten an ETF? | [Constrained portfolios and the ETF lab](learn:constrained-portfolios) | [ETF lab](learn:guide-research#etf-lab) |

## Tests on a family

| The question | Learn page | On the screen |
|---|---|---|
| Of many strategies or signals tried, which survive the luck of the best of many? | [Tests on a family](learn:multiple-testing) | Evaluate, Leaderboard, the ETF lab and Odds |

## Indicators

| The question | Learn page |
|---|---|
| How strong is the trend? | [ADX and DMI](learn:adx) |
| Which side of the trend, with a stop that follows it? | [Supertrend](learn:supertrend) |
| A channel by the range, and is the range squeezed? | [Keltner channels](learn:keltner) |
| The return from a year ago to a month ago | [12-1 momentum](learn:momentum-12-1) |
| How near the yearly high? | [Nearness to the 52-week high](learn:high-52w) |
| Is this bar's volume unusual for its time of day? | [Relative volume](learn:rvol) |
| The average price paid since an event | [Anchored VWAP](learn:avwap) |

## Ranking

| The question | Learn page | On the screen |
|---|---|---|
| Does a feature rank stocks by their next returns, net of costs, beyond luck? Which candidates, then? | [Cross-sectional ranking](learn:cross-sectional-ranking) | [Ranking](learn:guide-agents#ranking) |

## One rule for the evidence

- **A test before a use.** A feature or a strategy is used only after a test it could fail: out of sample, net of
  costs, and against the family it was chosen from (the false discovery rate, SPA and StepM). The ranking's
  composite was set before the data, so the test is honest.
- **Published is not current.** Anomaly returns are on average 26 % lower out of sample and 58 % lower after
  publication (McLean and Pontiff 2016, 97 predictors), and the average anomaly nets about 4 bp a month after costs
  and decay (Chen and Velikov 2023). Each page says what was found, where and when, and what is left.
- **The verdicts are words.** A result says whether it survives, with its q or p beside it; "Not tested" means no
  result yet, never a pass.

## What every page shares

- **Survivorship.** Today's lists leave out the stocks that fell out of them. The research universe keeps the S&P
  500's past members where a provider still has their bars and writes the share missing beside every universe-wide
  result; the trading universe holds today's symbols only.
- **Costs are a model:** the backtester's commission and slippage, the measured spread where it exists, else a
  stated cost a side.
- **In sample is said.** An optimum or a fit judged on the data it was found on is marked in sample.
- **Long-only ETFs are tilts,** not the academic long-short factors.
- **A candidate is not a buy,** and a backtest is not a prediction.
