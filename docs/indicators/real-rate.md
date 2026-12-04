# The real rate, and what was known when

Markets → **Israel over time** charts the Bank of Israel rate less inflation: the **real rate**. A month's CPI is
published only in the middle of the next month, so a series dated by the month it describes knows the future on the
days before the print. This page is the rule the real rate follows, a worked example, and what the number leaves out.
The inflation and CPI charts beside it, and the Planner's CPI, are dated by the month the CPI describes.

## What it answers

*"Is money at the bank earning more than prices rise, and what did someone know on that day?"*

A positive real rate means a deposit at the Bank of Israel rate gains buying power; a negative one means it loses
it. The chart answers it on every day with only what was public that day, so it can be read as the past was lived,
and a rule built on it (in a backtest, say) does not trade on a print that had not come out yet.

## Formula

### When a CPI is known

The CBS publishes month $m$'s CPI on the 15th of month $m + 1$, in the evening. One rule serves every month: the
CPI of $m$ is known **from the 16th** of $m + 1$. On day $t$ the last month known is

$$
k(t) = \max\{m : \text{published}(m) \le t\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$ | a day | date |
| $m$ | a month the CPI describes | month |
| $\text{published}(m)$ | the 16th of month $m + 1$ | date |
| $k(t)$ | the last month whose CPI is known on $t$: two months back on the 15th, one month back from the 16th | month |

### Inflation over 12 months

$$
\pi^{12}_m = 100 \left( \frac{I_m}{I_{m-12}} - 1 \right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $I_m$ | the CPI of month $m$ | index points |
| $I_{m-12}$ | the CPI of the same month a year before (matched by date, not by position) | index points |
| $\pi^{12}_m$ | the inflation over the 12 months to $m$ | % (Israel since 1994: about −3 to 15) |

### The real rate

$$
r_t = 100 \left( \frac{1 + i_t / 100}{1 + \pi^{12}_{k(t)} / 100} - 1 \right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $i_t$ | the Bank of Israel rate in effect on $t$ (from its decision day to the next) | % a year (0.1 to 4.75 since 2010) |
| $r_t$ | the real rate on $t$ | percentage points |

It is the Fisher ratio, not the plain difference $i - \pi$: what a deposit at $i$ buys after prices rose by $\pi$
(the user's choice, 2026-12-04, ADR 0102). Since 2010 the two differ by less than 0.2 point. The series moves only on
a decision day or a publication day, so it is a step on those days.

## Worked example

The rate is 4.50 % all along. December 2022's CPI is 100.0 and December 2023's 103.0; January 2023's is 100.5 and
January 2024's 103.8.

| Day | Last CPI known | $\pi^{12}$ | Real rate |
|---|---|---|---|
| 2024-01-16 to 2024-02-15 | December 2023 | 3.00 % | 1.46 |
| from 2024-02-16 | January 2024 | 3.28 % | 1.18 |

January's inflation is $100\,(103.8 / 100.5 - 1) = 3.28$ %. On 2024-02-15 it is not out yet, so the real rate there
still reads December's 3.00 %: $100\,(1.045 / 1.03 - 1) = 1.46$ (the plain difference would say 1.50). A series
that dated January's print at January would show 1.18 from 2024-01-01: six weeks before anyone could know it.

## How to read it

- **The sign is what matters.** Above zero, cash at the policy rate keeps its buying power; below zero, it loses
  it, which pushes savers into riskier assets.
- **It lags.** The inflation it subtracts is the last 12 months', not the next 12; a market's expected real rate
  (from linked and unlinked bonds) can differ.
- **Monthly prints are noisy.** The monthly CPI change jumps with the season (clothing and footwear, say); the 12-month
  inflation smooths it, which is why the real rate uses it.
- **Read a past day only with what was known.** The same rule holds for any macro series in a backtest: date a
  value by the day it came out, not by the period it describes. See [Lookahead and replay](learn:lookahead-and-replay).

## Where it comes from

- **The CPI and the rate:** the Bank of Israel's series, downloaded by the app (the Data chapter of the guide lists
  them; the snapshots in `backend/fixtures/macro`).
- **The publication day:** the CBS releases the CPI on the 15th of the next month at 18:30 (a day earlier when the
  15th is a Friday, a Saturday or a holiday). The app's rule (the 16th) is in `app/macro/derived.py`
  (`KNOWN_DAY`, ADR 0093).
- **The test:** changing a later print never moves an earlier value (a property test,
  `tests/unit/macro/test_derived.py`).

## Limits

- **One publication day for every month.** A print released early (before a holiday) counts as known a day or two
  late; never early.
- **The CPI is the published one.** Later revisions of the index are not tracked.
- **No expected inflation.** The real rate here is backward-looking; the market's break-even inflation is not
  shown.
- **The policy rate, not a deposit's.** A bank pays less than the Bank of Israel rate, so a saver's real rate is
  lower.
