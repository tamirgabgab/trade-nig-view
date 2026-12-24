# Goals and the employer's shares

The Portfolio page's **Goals** tab says how likely what you hold is to reach an amount by a day, and what monthly deposit would
make it likely enough. Its **Employer's shares** (Holdings) record what you were granted or bought at work, say what selling it
today would leave after tax, and its exposure table (Allocation) how much of everything hangs on that one company.

## What it answers

*"Will I have the down payment by 2036?"*, *"How much more a month would make it likely?"*, *"What are my RSUs worth after
tax?"* and *"How much of what I own falls if my employer does?"* It is an estimate from the past of what you hold today, and
not advice.

## Formula

**A month of the past**, for each account's mix of today, restored every month:

$$
R_j = \varphi \Big(s_0 + \sum_i s_i\, g_{ij}\, \big(1 + k_i (x_j - 1)\big)\Big), \qquad \varphi = (1 - f)^{1/12}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $R_j$ | the account's growth in the calendar month $j$, in shekels | about 0.8 to 1.2 |
| $s_i$, $s_0$ | the share of each holding, and of shekel cash and what has no past (both earn nothing) | fraction, sum 1 |
| $g_{ij}$ | the holding's growth with its dividends, or its stand-in's before it had prices | about 0.7 to 1.3 |
| $x_j$, $k_i$ | the dollar's growth in shekels, and the share of it the holding carries (1 in dollars, 0 in shekels or hedged) | about 1; 0 to 1 |
| $f$ | a fund's yearly fee | fraction |

**A world** is a possible future: blocks of 12 whole months of the past strung together up to the goal's day, the same months
for every account, the dollar and the CPI. A block starts in any month, and one that passes the last goes on from the first, so
every month is as likely as any other. There are 2,000. What was put in and what it grew to:

$$
P = V \prod_{m \le H} R_m + d \sum_{m=1}^{H} L_m \prod_{m < j \le H} R_j
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V$ | the account's value today | ₪ |
| $H$ | the whole months to the goal | count |
| $d$ | the monthly deposit, put in at each month's end | ₪ |
| $L_m$ | the CPI's level in month $m$ against today when the deposit rises with prices, else 1 | about 1 |
| $P$ | the account's value on the goal's day, before tax | ₪ |

**The tax on that day** is [the year's](learn:portfolio-risk-tax) on each account's gain above its indexed cost, the losses of
one account against the gains of the others. **The odds** are the share of the worlds in which what is left, in the shekels
of today, is at least the amount.

**By history and Cautious.** With $\mu$ the past's mean log growth a month above prices, and $r$ the yearly growth above prices
of Settings › Portfolio, the cautious odds add the same number to the log growth of every month:

$$
\delta = \min\Big(0,\ \frac{\ln(1 + r)}{12} - \mu\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mu$ | the mean log growth of everything the goal has, less the CPI's | about 0.004 a month |
| $r$ | the cautious yearly growth above prices | 3 % at first |
| $\delta$ | what is added to each month: the swings stay, the average falls, and it never rises | 0 or below |

**The deposit a goal needs.** What is left rises with $d$ in every world, so each world has the least deposit that reaches the
amount. The one that is enough in a share $p$ of $W$ worlds is the $\lceil pW \rceil$-th smallest of them.

**A tranche of the employer's shares sold today**, by section 102:

$$
\text{work} = \min\big(\max(R - E, 0),\ \max(S - E, 0)\big), \qquad \text{capital} = S - E - \text{work}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S$ | the price today | ₪ a unit |
| $E$ | what you paid for it: 0 for an RSU | ₪ a unit |
| $R$ | the reference: the average close of the 30 trading days before an RSU's grant, or the close of an ESPP's purchase day | ₪ a unit |

This is from the end of the 24 months on. Before it, all of $S - E$ is work income. The work part pays the rate of your income tax
bracket, the capital part 25 %, whatever Settings › Tax has for the accounts' gains.

## Defaults

- **The odds wanted:** 80 %; **the cautious growth:** 3 % a year above prices (both in Settings › Portfolio).
- **The amount and the deposit** are in the shekels of today; the switch in the goal makes them fixed.
- **The deposit** starts as the last 12 months' average into the accounts you tick.
- **The past:** the whole months since 2000 that everything in the goal has, 60 at the least.
- **The employer's shares** serve a goal only when ticked, and then only what vested. Their average growth is SPY's in shekels, with
  their own swings.
- **An RSU grant** vests over 4 years, a quarter of it after 12 months and the rest every 3 months, until you change it.
- **With no yearly income typed** in Settings › Tax, the work income is taxed at 47 % and the surtax is not counted.

## Worked example

**A deposit with no swings.** ₪100,000 in a study fund, ₪300,000 wanted in 10 years, and every month grows 0.5 %:

- the ₪100,000 alone become $100{,}000 \times 1.005^{120} = $ **₪181,940**;
- a shekel a month becomes $(1.005^{120} - 1) / 0.005 = 163.88$, so the ₪118,060 that are missing need **₪721** a month.

With swings, each of the 2,000 worlds needs a deposit of its own, and the table shows the one that is enough in 1,600 of them.

**What is left after tax.** The same ₪100,000 in a taxed account, all of it cost, the CPI up 20 % over the 10 years. The gain
above the indexed cost is $181{,}940 - 120{,}000 = 61{,}940$, its tax ₪15,485, and ₪166,455 are left: **₪138,712** of today's
shekels.

**Cautious.** A past of 5.2 % a year above prices has $\mu = 0.4224\,\%$ a month, and 3 % a year is $0.2463\,\%$: every month loses
**0.18 %**. ₪100,000 over 10 years at the average alone are ₪166,019 by history and ₪134,392 by the cautious one.

**How rough.** 312 months of past and 120 months to go: **2.6** separate spans. The odds have seen fewer than three
different decades.

**An RSU grant.** 160 units granted on 15 May 2023, the reference ₪400 and the price today, 20 November 2026, ₪600:

- 14 of the 16 tranches vested: **140** units worth **₪84,000**, and 20 units, ₪12,000, that you lose by leaving;
- the 24 months ended on 15 May 2025: $140 \times 400 = $ ₪56,000 is work income and $140 \times 200 = $ ₪28,000 a capital gain;
- with no income typed the tax is $0.47 \times 56{,}000 + 0.25 \times 28{,}000 = $ **₪33,320**, and **₪50,680** are left;
- at a price of ₪300 all of the ₪42,000 is work income: the fall below the reference lowers it, and is no loss of its own.

**An ESPP purchase before its 24 months.** 20 units bought at ₪340, worth ₪600: the whole ₪5,200 is work income, **₪2,444** of
tax.

**The exposure.** A portfolio of ₪500,000 has ₪20,000 of the same share: **4 %**. With what vested, $104{,}000 / 584{,}000 = $
**17.81 %**; with the units not vested too, $116{,}000 / 596{,}000 = $ **19.46 %**.

## How to read it

- **Read the two rows together.** The first promises that the past repeats; the second asks what is left if it was a lucky one. When
  only By history reaches the odds you want, you are counting on the luck.
- **The range matters more than the middle.** One in ten ends below the lowest number: could you live with it, or move the day?
- **The way to the goal** (its button under the table) is what would be left on each day if everything were sold then, in the same
  worlds. Its last day is the table's row. Where the lower edge passes the goal's line, nine in ten of the worlds are already there.
- **A larger deposit or a later day** moves the odds surely. A riskier mix widens the range too, and its higher average is only the
  past's.
- **The employer's row** in the exposure table is the one to watch: your salary hangs on the same company.

## Limits

- The worlds are made of the past of what you hold *today*. You chose it knowing how it did, so By history flatters it.
- Whole years are strung together, so a fall longer than a year is broken at random: the worst decades are rarer than they were.
- A few separate spans say little. Under one, the screen calls the odds a sketch.
- Not counted: the tax of going back to the mix every month, the tax on dividends on the way, the fee of selling, interest on
  shekel cash, and a loss carried from before. All but the last two flatter the odds a little.
- An account kept by its balances has no known gain so far: when it is not exempt, no tax is counted on that gain, and a line says so.
- 2,000 worlds: odds of 80 % are right to about two points as a count, which says nothing about the past being a guide.
- The employer's shares count as of the units you typed. A split after that is warned of and not applied by itself.
- Section 102 is by the trustee's capital-gains track. The other tracks and a grant before a company was listed are not here.
- What has not vested is in no total, and a goal never counts it.

## Where it comes from

- The goals (`backend/app/ledger/goals.py`) and the employer's shares (`backend/app/ledger/employer.py`): ADR 0244 (RM10); the way to
  a goal: ADR 0247 (RM11).
- The blocks of the past, joined in a circle: the circular block bootstrap of Politis and Romano (1992).
- Section 102 and the 24 months: [the Equity tab's pages](learn:section-102) and their sources.
- The stand-ins: [Risk and tax](learn:portfolio-risk-tax), from the Stress tab.
