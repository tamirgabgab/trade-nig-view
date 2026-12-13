# The research universe: the S&P 500, point in time

The research universe is every member of the S&P 500 since 2016, today's and past ones, with the days each was in
the index, plus the trading universe's US ETFs. It has daily bars only and is read by the background runs
([Relationships](learn:relationships), [Cross-sectional ranking](learn:cross-sectional-ranking)); the chart, the
watchlists and the scans keep their own symbols. The Sectors view's **Universe** tab loads it and says what is
missing.

## What it answers

*"Which stocks were in the index on each day? Of the ones that left, how many have bars I can trust? And are there
enough stocks for a ranking test to tell a real effect from noise?"*

## Formula

### Membership, point in time

Each member has one or more stays in the index, each from its first day to its last (both inclusive; no last day
while it is still in). A run over the past sees a stock on a day only when one of its stays holds that day:

$$
m_i(t) = \mathbf 1\big[\,\exists\, s \in S_i:\ f_s \le t \le \ell_s\,\big]
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S_i$ | stock $i$'s stays in the index since 2016 | usually 1 |
| $f_s$, $\ell_s$ | a stay's first and last day; $\ell_s = \infty$ while still in | dates |
| $m_i(t)$ | 1 if stock $i$ was in the index on day $t$, else 0 | 0 or 1 |

The members on a day come from the stays alone: a stay that starts after the day changes nothing (a property test
checks it). A renamed company is one member under its newest ticker, with the stays of every name.

### Bars that are its own

A ticker can pass to another company after the first one left. A member's bars are taken as its own only if they
cover at least 90% of the NYSE sessions of its stays from the first year:

$$
\text{covered}_i = \frac{\#\{\text{sessions of its stays from } Y \text{ with a bar}\}}{\#\{\text{sessions of its stays from } Y\}} \ge 0.9
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $Y$ | Settings › Quant's **Daily bars from** (January 1 of that year) | 2016 |
| $\text{covered}_i$ | the share of its sessions in the index that have a bar | 0 to 1 |

### The share of past members missing

Once nothing is queued, the survivorship limit written beside every result over the universe is:

$$
\text{missing share} = \frac{P_{\text{missing}}}{P}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$ | past members (out of the index today) whose last stay ends on or after $Y$ | about 240 |
| $P_{\text{missing}}$ | those without bars, or whose bars are not their own | 0 to $P$ |

### Why the whole index: the power of a ranking test

A month's rank-IC over $N$ stocks has an error of about $1/\sqrt N$, so the mean of $M$ months has an error of about
$1/\sqrt{NM}$ and its t-statistic is roughly:

$$
t \approx \overline{IC}\,\sqrt{N\,M}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\overline{IC}$ | the mean monthly rank-IC | 0.02 to 0.05 for a useful feature |
| $N$ | stocks a month | 67 (the trading universe's stocks) to about 500 |
| $M$ | months of data | |
| $t$ | the mean IC's t-statistic | 2 is the usual bar |

This is a rough bound, not a test: the IC also varies between periods, and that adds to the error.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Daily bars from | 2016 (2016 to 2025) | Settings › Quant › Research universe |
| Share of sessions a member's bars must cover | 90% | `app.data.research.COVERED` |
| Membership file starts | 2016-01-01 | `scripts/research_universe.py` |
| Membership file as of | 2026-08-18: 745 members, 503 of them today's | `backend/config/research/sp500_members.csv` |
| Loads | nothing before **Load**; then the backfill queue keeps the bars current, after the trading universe | Sectors › Universe |
| Load order | today's members one sector at a time in turn, then the past members | `ResearchUniverse.order` |

2016 is Alpaca's first year of daily bars, kept for the past members Yahoo no longer lists. A later year loads less
and skips the members that left before it; an earlier one downloads the members again from it.

## Worked example

**Membership.** A stock with two stays, 2016-01-04 to 2018-06-29 and 2020-03-02 to today. On 2019-05-01 no stay holds:
$m = 0$, and a test on that day leaves it out. On 2021-01-04 the second stay holds: $m = 1$.

**Its own bars.** Its stays from 2016 hold 1,000 NYSE sessions and its bars are on 850 of them:
$850 / 1000 = 0.85 < 0.9$. It is counted missing, with the reason *"its bars cover 85.00% of its sessions in the
index: not taken as its own (the ticker may now be another company's)"*.

**The share missing.** With 242 past members and 30 of them missing, the share is $30/242 = 12.40\%$.

**Power.** With a mean rank-IC of 0.03: on 67 stocks, $t \approx 0.03\sqrt{67 \cdot 66} = 1.99$ takes 66 months; on
200 stocks, $0.03\sqrt{200 \cdot 22} = 1.99$ takes 22; on 500, $0.03\sqrt{500 \cdot 9} = 2.01$ takes 9. Ten years of
the whole index ($M = 120$) give $0.03\sqrt{500 \cdot 120} = 7.35$, room for the false discovery rate over many tests.

## How to read it

- **Load** starts the downloads (a download each, behind the chart's). Then the line reads *"Loading in the
  background: … loaded, … still queued"* and, when done, *"Loaded: … of … members; the backfill queue keeps their
  bars current."*
- **Members** (today and past), **Loaded** (and how many from Alpaca), **Missing**, **Failing** (tried again later),
  **ETFs** and **Membership** (the file's as-of date).
- **Survivorship:** the share of past members missing, known once the load ends. Every result over the universe
  leaves them out.
- **Today's members by sector:** members and loaded by sector. Past members have no sector: they are in the row
  **Past members, or no sector**.
- **Missing members:** each with **In the index** (**Today** or **In the past**) and **Why**: no provider has its
  bars, or its bars are not its own.
- The Ranking tab's **Past members** line and the Relations tab's **Stocks** line read the same universe.

## Evidence

The research universe is data, not a signal: its evidence is about the bias it removes.

- Brown, Goetzmann, Ibbotson and Ross (1992) showed that a sample of survivors alone biases performance studies: the
  ones that failed are gone, so what is left looks better than it was.
- Elton, Gruber and Blake (1996) measured the same survivorship bias in US mutual funds' performance since 1976.
- Shumway (1997) found that CRSP was missing many delisting returns, and that the missing returns of negative
  delistings are large (CRSP since 1962). Shumway and Warther (1999) put the delisting return of Nasdaq stocks
  delisted for performance at about -55%.
- A universe of today's index members alone holds exactly the stocks that rose to get in or stayed in. Point-in-time
  membership puts the ones that left back, on their days, as far as their bars exist.

## Decay

There is no alpha to decay. What ages is the membership file.

- The file is as of 2026-08-18. The index changes about 20 to 25 times a year: after the as-of date a new member is
  missing, and a stock that left is still counted in (its last stay has no last day).
- A renamed ticker joins its old name's stays only through `renames.csv`, which comes from Alpaca's corporate actions
  when its keys are set.
- Refresh both with `scripts/research-universe` (`.\scripts\research-universe.ps1` on Windows) on your machine, review
  the diff, and commit `backend/config/research`. The Universe tab names the script.

## Limits

- **The source:** `fja05680/sp500` is built from Wikipedia's list of changes. A missed change or a wrong date moves a
  stay; the 90% rule and the missing list make the worst case (another company's bars) visible instead of silent.
- **Past members' sectors are unknown:** only today's list has sectors, so sector work (a sector ETF as benchmark,
  the table by sector) uses today's members only.
- **Providers miss delisted stocks:** Yahoo no longer lists many past members; Alpaca's adjusted daily bars keep many,
  not all. A past member with no bars is missing. One with bars still has no delisting return: the move after its
  last trading day, which Shumway found large for negative delistings, is in no bar.
- **The 2016 start:** about ten years with one crisis (2020) inside; the dot-com crash and 2008 are not in it.
- **The trading universe:** a ranking also counts the trading universe's stocks outside the index, on every day.
  They were chosen today: that part of the sample is not point in time.
- The listing exchange is not in the files: every member uses the NYSE calendar.

## Where it comes from

- `fja05680/sp500` (MIT licence), *S&P 500 Historical Components & Changes*, built from Wikipedia's *List of S&P 500
  companies* (CC BY-SA); the attribution is in `NOTICE` and the licence beside the files.
- Brown, S. J., Goetzmann, W., Ibbotson, R. G. and Ross, S. A. (1992), *Survivorship bias in performance studies*,
  Review of Financial Studies 5(4).
- Elton, E. J., Gruber, M. J. and Blake, C. R. (1996), *Survivorship bias and mutual fund performance*, Review of
  Financial Studies 9(4).
- Shumway, T. (1997), *The delisting bias in CRSP data*, Journal of Finance 52(1).
- Shumway, T. and Warther, V. A. (1999), *The delisting bias in CRSP's Nasdaq data and its implications for the size
  effect*, Journal of Finance 54(6).
- Grinold, R. C. (1989), *The fundamental law of active management*, Journal of Portfolio Management 15(3), for why
  breadth matters.
- ChartLab: `app/data/research.py`, `app/api/research_universe.py`, `backend/config/research/`,
  `scripts/research_universe.py`, ADR 0148; `docs/QB_PLAN.md` (QB4, and "Answers before QB4").
