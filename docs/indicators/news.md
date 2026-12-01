# News (`news`)

How many news **headlines** each bar has, and how that compares with the symbol's usual. Only for US stocks and
ETFs, from 2015. Counts only: a headline has no sentiment score here, so the indicator says how much was written,
never which way.

## What it measures
Benzinga's headlines come through Alpaca with the time each was written and the symbols it names. A bar counts
the headlines that came out after the previous bar's close and by its own close, so a headline after the close, or
over a weekend, counts in the next session's bar: it was not known when the earlier bar closed. A large company has
headlines almost every day, a quiet one some weeks none, so the count is compared with the symbol's own usual: the
median of the bars before.

## Formula

$$
\textcolor{#787B86}{n_t} = \#\{\text{headlines } h : e_{t-1} < h \le e_t\}, \qquad
u_t = \operatorname{median}(n_{t-L}, \dots, n_{t-1}), \qquad
\textcolor{#2962FF}{\text{ratio}_t} = \frac{n_t}{\max(u_t, 1)}
$$

A bar is **unusual** when it has at least $m$ headlines and at least $k$ times the usual:

$$
\textcolor{#FF6D00}{\text{unusual}_t} \iff n_t \ge m \ \text{ and } \ \text{ratio}_t \ge k
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $e_t$ | the close of bar $t$ (the session's close for a daily bar) | time |
| $\textcolor{#787B86}{n_t}$ | the headlines of bar $t$ that name the symbol | count, 0 to dozens |
| $u_t$ | the median of the $L$ bars before | count |
| $\textcolor{#2962FF}{\text{ratio}_t}$ | the count against the usual (a median under one counts as one) | 0 and up, 1 = usual |
| $L$, $k$, $m$ | the usual's window, the factor, the minimum count | bars, times, headlines |

## Defaults
$L = 60$ bars (about three months of daily bars), $k = 3$, $m = 3$. The orange bars are the unusual ones; the
chart's News marks, the News panel's event study and its list of headlines use the same rule.

## Warm-up
$L + 1$ bars: a frame's first bar has no previous close, and the usual needs $L$ known bars before. A bar whose
headlines were not downloaded is empty, never zero, and so is every ratio whose window holds it.

## How to read it
- **An orange bar** had several times the headlines of a normal one: earnings, a guidance change, a merger, a
  lawsuit, a downgrade. Open the News panel to read them.
- **The ratio** says how unusual a day was for this symbol: 1 is a normal day, 5 is five times the usual.
- **A count of zero** is a known quiet bar; an empty bar is one whose headlines were not downloaded (before 2015,
  a symbol without news, or the backfill has not reached it).
- **The event study** in the News panel shows what the price did around the unusual days, against SPY.

## Why it works
Attention moves prices: a surge of headlines usually means new information, and new information means larger
moves than usual on the day and often after it. The count says nothing of whether the news was good or bad, but
it marks the days on which the market had something to price.

## Combine with
- **[Historical volatility](learn:historical-volatility)**: do the unusual days come with larger moves?
- **[Volume SMA](learn:volume-sma)**: a news day is often a volume day too.
- **Strategy rules**: `News ratio < 3` keeps a strategy out of unusual news days; `News count >= 1` trades only on
  days with news.

## Differences vs TradingView
- TradingView shows a news feed beside the chart but no count indicator. The headlines here are Benzinga's, from
  Alpaca's market-data API.

## Pitfalls
- **No direction.** A burst of headlines can be good or bad news; the indicator does not guess.
- **Counted when written.** A headline counts at its own time; an update to it later does not move it.
- **One source.** Benzinga writes more about large companies; a small one with real news may stay under the
  minimum of three.
- **The live bar** counts what came so far, refreshed every five minutes while the app runs.

## Exercise
1. Add the indicator to AAPL's daily chart. Which of last year's orange bars were earnings days?
2. Open the News panel: is the move after an unusual day larger than after an ordinary one?
3. Change the factor to 5: how many unusual days are left?
