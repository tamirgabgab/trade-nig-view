# Withdrawals: what is left, and for how long

The Withdraw tab turns the Planner around. There is a capital, money comes **out** of it every month by a rule, and
the page shows how long that lasts, or what it pays, and what is left. This page is the month the engine runs, and
the two rules on top of it.

## What it answers

*"I have a million in the market. If I take ₪10,000 a month after tax, when does it end? And if I take 4 % a year
instead, what does that pay?"*

A withdrawal plan has two outputs, not one: **money taken** and **money left**. So each rule leads with its own
headline. A fixed amount can run out: the page says when, or that it lasts. A percent of the account shrinks with
the account but never stops by itself: the page leads with the income it pays.

## Formula

### The month as one event

Every month date $k = 1 .. T$ (the first one a month after the start) is one event: the account's fee, a sale of
the same fraction $\psi_k$ of every asset, and the tax of that sale.

$$
\begin{aligned}
\text{fee}_k &= \min\big(H_k,\ H_k\,(1 - (1 - \text{mgmt})^{1/12}) + \text{monthly}\big) \\[4pt]
\text{tax}_k &= \text{rate}_{\text{gains}} \cdot \max\big(\psi_k\,U_k - \text{carried}_{k-1},\ 0\big) \\[4pt]
\text{net}_k &= \psi_k\,(1 - \text{sell})\,H_k - \text{tax}_k - \text{fee}_k
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $k$, $T$ | a month date, counted from the start; the plan's last one | months, 1 to 1,200 |
| $H_k$ | the account's value on month date $k$, before the month's sale; $H_0$ is the starting capital | ₪ |
| $\psi_k$ | the fraction of every asset sold in month $k$ | 0 to 1 |
| $\text{mgmt}$, $\text{monthly}$ | the Market tab's yearly management fee and fixed monthly fee | 0 to 2 % a year; ₪ a month |
| $\text{sell}$ | the Market tab's sell commission | 0 to 1 % |
| $U_k$ | the gain if all of the account were sold on date $k$: what it would bring after the commission, less its cost ([the cost of what is sold](learn:cost-basis)) | ₪, negative in a loss |
| $\text{carried}_{k-1}$ | a loss carried from earlier sales, set against this gain first | ₪, 0 or more |
| $\text{rate}_{\text{gains}}$ | the tax on a capital gain | 25 % |
| $\text{fee}_k$, $\text{tax}_k$, $\text{net}_k$ | the month's fee, its tax, and what reaches the hand | ₪ |

What the sale leaves after its tax pays the fee first; the rest is the income. Dividends are reinvested on the way,
net of their tax, and join the cost.

### A fixed amount, net in hand

The rule names what reaches the hand, $R$ in shekels of the first day. Month $k$ owes it raised by the CPI (the
default), or $R$ itself with the box unticked. The fraction is the one whose sale leaves that after its tax and the
fee:

$$
\begin{aligned}
R_k &= R \cdot \frac{\mathrm{CPI}_k}{\mathrm{CPI}_0} \\[4pt]
\psi_k &= \frac{R_k + \text{fee}_k}{(1 - \text{sell})\,H_k - \text{rate}_{\text{gains}} \cdot U_k}
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $R$ | the amount asked for, net, in shekels of the first day | ₪ a month |
| $R_k$ | what month $k$ owes: $R$ raised by the CPI since the first day | ₪ |
| $\mathrm{CPI}_k$ | the consumer price index on month date $k$ (the Market tab's inflation) | index |

The second line holds while the gain is positive and no loss is carried; a carried loss puts a kink in it, which
[the cost page](learn:cost-basis) works through. A fraction above 1 sells everything and pays what there is.

### A percent of the account

The rule names a yearly share $\omega$ of the account, and a twelfth of it is **sold** every month. The income is
what that sale leaves:

$$
\psi_k = \max\Big(\frac{\omega}{12},\ \psi_k^{\text{fee}}\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\omega$ | the yearly share of the account sold: a percent a year divided by twelve each month, not an effective rate | 2 to 8 % a year |
| $\psi_k^{\text{fee}}$ | the fraction whose sale pays the month's fee alone (more is sold only when the fee needs it) | 0 to 1 |

So under this rule what is left does not depend on the cost share: only the income does.

### What is above a target balance

The rule names a target balance $T$ in shekels of the first day (the account's value on the first day by default).
Once a year, in months $1, 13, 25, \dots$ (or every month with **Decide every month**), what the account holds above
the target is spread over the instalments until the next decision, and held between a least and a most a month:

$$
\begin{aligned}
x_k &= \frac{\mathrm{CPI}_k}{\mathrm{CPI}_0} \quad (\text{or } 1 \text{ with the box unticked}) \\[4pt]
w &= \operatorname{clip}\!\Big(\frac{V_k / x_k - T}{n},\ W_{\min},\ W_{\max}\Big) \\[4pt]
R_k &= \max(w, 0)\cdot x_k
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $T$ | the target balance, in shekels of the first day | ₪ |
| $V_k$ | the account's value in the decision month, before its sale | ₪ |
| $x_k$ | the CPI since the first day, which keeps $T$ and the amounts real | index, about 1 |
| $n$ | the instalments until the next decision: 12, or 1 when deciding every month | months |
| $W_{\min}$, $W_{\max}$ | the least and the most a month; a negative least allows money in | ₪ a month |
| $w$ | the amount of each month until the next decision, in shekels of the first day | ₪ a month |
| $R_k$ | what month $k$ owes, net, sold for as under a fixed amount | ₪ |

A negative $w$ asks for money from outside. The month's own cash (rent, dividends) pays first; the rest comes in up
to the cap $C$ a month, buys the mix at the buy commission, and becomes a new holding with its own cost, sold last:

$$
\begin{aligned}
\text{wanted}_k &= \max(-w, 0)\cdot x_k - \max(\text{cash}_k - \text{fee}_k, 0) \\[4pt]
\text{injected}_k &= \operatorname{clip}(\text{wanted}_k,\ 0,\ C\, x_k)
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C$ | the injection cap a month, in shekels of the first day | ₪ a month |
| $\text{cash}_k$ | the month's cash before any sale: an apartment's rent, the account's cash | ₪ |
| $\text{injected}_k$ | what is put in from outside in month $k$ | ₪ |

The plan **fails** in a month that asks for more than the cap, ends below the floor $F\,x_k$, or does not pay its
amount in full. With $W_{\min} = W_{\max} = A$ the rule is a fixed amount $A$, and with $W_{\min} \ge -C$ the cap
never binds. Run history and Simulate search the targets that last in a share $\alpha$ of the realizations: a target
of 0 sells everything in the first year, so lasting gets easier as the target rises, up to where it asks for more
than the cap. The lowest target that lasts is found by halving an interval; the highest only when $W_{\min} < -C$.

### Needs, a pension and money in

Beside the rule (TY3), dated needs $S_k$ and money in $I_k$ (once, or every so many years; a date falls on the first
month date on or after it), a pension $P_k$ from an age, and a personal inflation $e$ above the CPI. All are typed in
shekels of the first day:

$$
\begin{aligned}
c_k &= \mathrm{CPI}_k / \mathrm{CPI}_0, \qquad \pi_k = (1 + e)^{k/12} \\[4pt]
\text{need}_k &= S_k\, c_k\, \pi_k, \qquad \text{in}_k = I_k\, c_k, \qquad \text{pension}_k = P_k\, c_k
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S_k$, $I_k$ | a need, and money in, in month $k$ | ₪ |
| $P_k$ | the pension, net, from the month of its age | ₪ a month |
| $e$ | the personal inflation above the CPI | % a year, 0 by default |
| $\pi_k$ | it also raises a fixed amount's and guardrails' amount | index, about 1 |

Money in is bought at the start of its month, before the sale. A need is sold for and paid first, before the
month's income; a month that cannot pay it is short. The pension joins the month's cash: a rule of an amount (a
fixed amount, guardrails, a target) sells that much less and its amount stays the whole income; a rule of a share
(a percent, VPW, a floor and a ceiling) adds it to its income.

### When the money ends

A month is **short** when a fixed amount (or a target's) is not paid in full, or when the account is empty with no apartment left.
The money ends at the first month of the run of short months that lasts to the end:

$$
k_{\text{end}} = \min\{\,k : \text{every month from } k \text{ to } T \text{ is short}\,\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $k_{\text{end}}$ | the month the money ends; none when the last month is paid in full | month, 1 to $T$ |

A short month followed by full ones again (before an apartment's sale) is counted and dated on its own, but it is
not the end.

### An apartment in the balance

An apartment the user already owns gives cash every month, $\text{cash}_k$: the rent received after its vacancy and
its tax, less the mortgage payment and the owner costs. Living in it gives no cash. The account owes, before the
withdrawal:

$$
D_k = \text{fee}_k - \text{cash}_k
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\text{cash}_k$ | what the apartment gives in month $k$ while it is held; negative when its costs are more than its rent | ₪ |
| $D_k$ | what the account owes in month $k$ before the withdrawal: the fee and what the apartment does not pay itself | ₪ |
| $\mathrm{NW}_k$ | what the apartment's sale in month $k$ would leave: its value less the selling costs, the loan and its early-repayment fee, and the betterment tax ([the apartment's ledger](learn:rent-or-buy)) | ₪ |

A fixed rule sells for $R_k + D_k$, and invests a surplus of rent; a percent rule sells its twelfth (more when $D_k$
needs it) and adds $\text{cash}_k$ to the income. The apartment is kept, sold on a date, or sold when the account
cannot pay the month; whatever the role, it is sold the month the account cannot pay $D_k$. Its sale puts
$\mathrm{NW}_k$ into the account; a sale that owes more than it brings leaves a debt, paid first from what comes
after.

## Worked example

A pension equal to a fixed amount of **5,000** a month sells nothing: the account of 1,200,000 is still 1,200,000 a
year later. A need of **1,000,000** in month 2 of a fixed 1,000 a month from 1,002,000 takes all that is left: months
1 and 2 pay their 1,000, and the money ends in month 3.


A capital of ₪1,000,000 that does not grow (an assumed return of 0 %), half of it cost, a 25 % tax, no fees, and
₪10,000 a month net, not indexed, from 2030-01-15 for ten years. A sale is half gain, so each month sells

$$
\psi_k H_k = \frac{10{,}000}{1 - 0.25 \times 0.5} = 11{,}428.57
$$

about **11,429** a month, of which **1,429** is tax. Eighty-seven months take 994,286. Month 88 finds **5,714**
left: sold, it brings **5,000** net, so it is short, and the money ends on **2037-05-15**. All in all **875,000**
reached the hand and **125,000** went in tax.

The same with all of the capital cost lasts 100 months: the money ends on 2038-06-15. With an apartment worth
2,000,000 (no costs, no growth, lived in), **sold when the account runs out**, the sale comes on **2038-06-15**, pays
the last twenty months, and **1,800,000** is left at the end.

**A target balance.** The same ₪1,000,000, half of it cost, with a target of ₪900,000, a least of −2,000 a month,
not indexed, for three years. Month 1 finds 100,000 above the target: **8,333.33** a month for a year, each sold for
$8{,}333.33 / 0.875 = 9{,}523.81$, so the tax takes **14,285.71** in the year and month 13 finds **885,714.29**.
That is 14,285.71 below the target, so $w = -1{,}190.48$: with a cap of 1,500 a month that much is put in each month
of the second year, the account is back at **900,000** in month 25, and nothing more is taken or put in. With a cap
of 1,000 month 13 asks for more than the cap, and the plan fails on **2031-02-15**.

**The targets that last** (TY1). ₪1,000,000, all of it cost, on a world that does not move, decided once a year,
with a least of −2,000, a cap of 1,000 a month and a floor of ₪800,000. A target below the floor fails: the
year's withdrawals take the account down to the target by month 12. A target above the account lasts while the
year's injections, at most 1,000 a month, can bring the account up to it:
$1{,}000{,}000 + 12 \times 1{,}000 = 1{,}012{,}000$. So the targets that last run from **800,000** to **1,012,000**,
each found to a thousandth of it.

**Money in, repeats and a personal inflation** (TY3). From 1,200,000 at a fixed 5,000 a month, flat, no tax,
**100,000** in month 6 is bought at the start of its month, and the year ends at **1,240,000** instead of
1,140,000. A need dated 2030-06-01 and again every two years, in a plan from 2030-01-15, falls on the first month
date on or after it, **2030-06-15**: months **5**, **29** and **53** of a five-year plan. A personal inflation of
2 % a year above a flat CPI raises a fixed 10,000 to $10{,}000 \times 1.02^{6/12} = 10{,}099.50$ in month 6 and
to **10,200** in month 12, and a need of 100,000 in month 24 to $100{,}000 \times 1.02^2 = 104{,}040$.

All of them can be retyped in the Withdraw tab: "An assumed yearly return" at 0 %, the Market tab's fees at 0.

## How to read it

- **A fixed amount** leads with *The money ends* or *Lasts*. The tax bounds beside it (a cost share of 0 % and
  100 %) show how much the unknown purchases could move that date.
- **A percent** leads with the income: the first month, the lowest month in shekels of the first day, the last.
  Its balance is the same at every cost share; its income is not.
- **Needs paid** totals the dated needs, and the years add their column.
- **The chart** shows the balance and the income over time, with a band between the two tax bounds.
- **A target balance** leads with *The plan fails* or *Lasts*, then what was injected: in all, in shekels of the
  first day, at the objective's discount rate, and the net cash flow (taken less injected). The chart adds a panel
  of the injections, and the years a column.
- **With an apartment** the cards add what became of it and the net worth: what selling the account and the
  apartment would leave.

## Where it comes from

The net of a sale is linear in the fraction sold while its gain stays taxed at one rate. Selling $\psi_k$ of
everything brings $\psi_k (1 - \text{sell}) H_k$ and realises the gain $\psi_k U_k$, so

$$
\text{net}_k + \text{fee}_k = \psi_k \big((1 - \text{sell}) H_k - \text{rate}_{\text{gains}} \, U_k\big)
$$

and setting the left side to $R_k + \text{fee}_k$ gives the fraction above. The planner does not know the
purchases behind a capital typed in; the cost share stands for them, and [the cost page](learn:cost-basis) shows
why its two ends are bounds.

## Limits

- One sale a month, at the close of the first trading day on or after the month date; the sell commission stands
  for the spread too.
- The same fraction of every asset is sold, so the mix drifts with the market and is never traded back.
- Only cash counts: a rent saved by living in the apartment is not income here (in the Compare tab it is).
- A debt left by an apartment's sale bears no interest.
- Tax rules change, and the rates are fields. The numbers are a model, not advice.
