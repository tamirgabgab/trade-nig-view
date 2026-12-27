# ADR 0283 — Hindsight's limits, and the weights of the portfolio: a method for each, and what each one proves

- Status: Accepted (2026-12-27)
- Round: MX4 of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Builds on ADR 0279 (the search), 0280 (the replay), 0281 (the tab) and 0282 (its pictures). No new dependency, no change of `app.db`; with no limit on, no
  number moves. No Claude tool reads it.

## Context
With no limit the best route puts all the money in one stock at a time, as that is where the most is. The user keeps that as the default: it is the mathematical ceiling. Beside it they asked for the limits of the plan and for
**the weights of a portfolio**: a share of every stock that is kept.

Asked before building, the user chose: **all three** ways to weigh (a range for each stock, fixed weights of their own, the best fixed weights); by default the weights are kept **with new money only**; sales stay **first in, first
out, with a range** shown when that matters; **every sale of the whole account is one switch**; limits that clash are **blocked, with the reason**; all of it in one round.

## Decisions
### A method for each limit, and what it proves
The answer says which it is: **exact**, a **range** (a plan the replay ran, and a bound no plan can pass), **found** (no bound), or **given**.

| Limit | Method (`app/hindsight/`) | What it proves |
|---|---|---|
| A range of each purchase; always invested | `split.py`: the route's own recursion, each purchase filling its best stocks in order | Exact, but for lots and losses (below) |
| At most $K$ switches of the whole account | `account.py`: dynamic programming over (date, switches used). More in hand never leaves less, so the most is all that is kept | Exact; its own bound runs backwards over (worth of a shekel, what the deposits add, worth of a late refund) |
| At most $m$ stocks | `subset.py`: the recursion on every group, many at once, up to 20,000 groups; past it a group is grown and improved by swaps | Exact, or a range |
| A standing order | `split.py`: one choice of stock for all the deposits between two decisions | Exact; a range when a stock stops trading |
| The best days, $N$ months apart | `free.py`: never sold, a recursion over the purchase dates; with switches, every regular calendar and then moves of a date | Exact, or a range (each shekel on its own days) |
| A range **kept** on every switch day | `kept.py`: prices on the shares, and a plan improved by the replay's own arithmetic | A range |
| Fixed weights | `mix.py`: no search | Given |
| The best fixed weights | `mix.py`: many mixes at once, moved in whole percents from the best single stocks | Found |

`search.py` reads the plan and picks. The tests hold each one to every plan there is on small invented worlds, or to a linear programme's recorded answer.

### A range that is kept: prices on the shares
A share is of the account, so what one shekel may do depends on where the others are, and the recursion breaks. A price $\pi_a(d)$ on each share on each switch day brings it back: a plan inside the range gives nothing up when each shekel of
stock $a$ held over day $d$ is paid $\max_{w \in W_d} w \cdot \pi(d) - \pi_a(d)$, since those payments add up to no less than nothing. So the best route with the payments is a bound **whatever the prices are**, and the lowest of them is the linear
programme's answer. They start from the prices that are right when everything is sold on every switch day, and go down the bound's slope. Starting there is what makes it work: from zero prices the bound of 180 monthly decisions was
thousands of times the plan; from these it is within 5% of it, and within 1% or so on the plans most people would type.

The plan is improved by moving parts of a day's shares, each move run through the whole plan. Against the linear programme on 12 invented worlds of five years the bound was above it by 0.04% (median) and the plan at most 1.7% under it.

### Weights in the replay: a level
A purchase that is split needs only shares on its order. Weights that are kept need the account: a new kind of instruction, a `Target`, says what the shares are on a day and whether one may sell for them. There is one level $L$ at which the stocks under $w_a L$
are bought up to it, those over it are sold down to it, and the purchases cost what is in hand after the sales **and the year's tax on them**. It is found by false position with the real sales priced dry, so after a target that sells the shares hold to
$10^{-9}$ with every fee, on the four tax bases. With new money only, the same level with no sales pours the money into what is under its weight.

A stock that does not trade yet leaves its weight to the others by theirs. What the weights leave of 100% stays in cash.

### First in, first out, and why a split is rarely "exact"
A split buys the same stock on many days, and the search may want a later purchase sold before an earlier one. The law's order takes the oldest, so the replay leaves a little less (up to 4% in the invented worlds, usually nothing). The screen's sum is the replay's and
its bound the search's, so the two are shown as a range and never called exact. The plan had said "exact" here; it is corrected.

### What does not go together is refused
`CLASHES` names 27 pairs with a sentence each: a switch moves the whole account, so it cannot be counted while the money is split; and so on. The form disables the second of the two and says why and what to change; the server refuses the
same pairs. Nothing is dropped silently. A limit that is on is never disabled, or two could hold each other.

### The same plan without its limits stands beside it
As a column, a line of the graph when asked for, and a sum under the answer: what the limits cost. For the best days it is the plan that trades every $N$ months from the first deposit.

## What the review found
Eleven findings, all fixed, each held by a test that fails without the fix: *always invested* skipped a buying day to dodge a bad half year; the best weights were rounded out of a range typed in fractions; a standing order counted a year of holding
from the deposit's date and not from the decision's; the best days could leave less than the calendar beside them, as the first month was counted from its day; hundreds of allowed switches took minutes with no way to stop; days never sold, solved exactly, were shown as a wide range;
a stock whose last bar was the first trading day of a month was not sold on it; two fields of the form disabled each other; the range was blocked by a choice no longer on screen; the plan without limits kept the holding times; and the text of the best weights
promised more than was checked. Looking for more, one more was found: a deposit that waits in cash over several dates was priced as taxed on each of them, which put the bound of the switches 0.005% too low.

## How it is held
- **Every plan there is,** on invented legs: 40 splits in tenths, 20 standing orders, 30 of the switches (and the bound against refunds that come late), 24 of the stocks, 24 of the days.
- **A linear programme** (HiGHS, outside the repo, `scripts/make_hindsight_fixtures.py`): 16 kept ranges.
- **The replay:** targets by hand (new money, a rebalance that pays its tax, a band, a share in cash, whole shares), then on every cost and tax base; many mixes at once equal it to $10^{-9}$.
- **From the plan to the account:** every limit in five worlds, never above its bound; a looser limit never leaves less.
- **Speed:** 60 stocks over 30 years, a decision every half year, under 20 seconds for the heaviest.
- The demo's steps 2271 to 2276 as an E2E test, and 2277 on the user's own data in the demo day.

## Consequences
- MX5's ladder can stand on `search.py`: each step is a plan with one limit less.
- *Not proved:* the best fixed weights, and the best days with switches: good plans, and the bound of the days is wide (tens of percent), as each shekel in it picks its own.
- *Left for later:* buying an index between two decisions; weights copied from the Market plan's mix.
