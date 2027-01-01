# The real portfolio's risk and tax

The Portfolio page's **Risk** tab says how much the portfolio could lose in a bad day, week or month, whether that number
held on the past, which holding carries that risk, and which of your rules it crosses; its **Stress** tab says what a crisis
would do to the holdings of today, and what would lose an amount you type; its
**Income & tax** tab estimates the capital-gains tax of each year from the lots you sold, with the set-offs Israel allows, and
adds up what it all costs a year.

## What it answers

*"How much could I lose tomorrow on a bad day, and who is to blame?"*, *"Can I trust that number?"*,
*"What would 2008 do to what I hold now?"*, *"What would it take to lose a fifth of it?"* and *"What tax do my sales of
this year owe, after the losses and the dividends set off?"* All read the same positions and lots as the other tabs.

## Formula

**Value at risk (Normal)** a day ahead, at level $\alpha$, of the weights $w$ with the daily returns' mean $\mu$ and
covariance $\Sigma$ (each security's return in shekels, the dollar's move in it):

$$
\mathrm{VaR} = -w^\top \mu + z_\alpha \sqrt{w^\top \Sigma\, w}, \qquad c_i = w_i \Big(-\mu_i + z_\alpha \frac{(\Sigma w)_i}{\sqrt{w^\top \Sigma\, w}}\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $w$ | each holding's share of the covered value | fraction, sum 1 |
| $\mu$, $\Sigma$ | the window's mean daily return and its covariance (Settings › Quant's estimator) | per day |
| $z_\alpha$ | the Normal quantile of the level | 1.645 at 95 % |
| $c_i$ | holding $i$'s **component VaR**: its part of the VaR; the parts add up to the VaR | fraction of the value |

**A week and a month ahead** read real ones, not the day's times $\sqrt{h}$. With $V_t$ today's shekels held on the past
prices and $h$ weekdays in the period,

$$
R_t = \frac{V_{t+h}}{V_t} - 1, \qquad \mathrm{VaR} = -\bar R + z_\alpha\, s_R, \qquad \mathrm{ES} = -\bar R + \frac{\varphi(z_\alpha)}{1 - \alpha}\, s_R
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $R_t$ | the portfolio's return over $h$ weekdays, one starting each weekday | fraction |
| $h$ | the period | 5 for a week, 21 for a month |
| $\bar R$, $s_R$ | the mean and the standard deviation of those returns in the window | 2 years for a week, up to 8 for a month |
| $\varphi$ | the Normal density | 0.103 at 95 % |

The **filtered historical** rescales every holding's days to today's volatility (an EWMA), compounds them to periods, and
reads the quantile and the mean beyond it.

**The tests.** Each past period is forecast from what was known at its first close; it is a break when its loss is above
the VaR. With $T$ periods that do not overlap, $n$ breaks and $L_t$ the losses:

$$
E[n] = (1 - \alpha)\, T, \qquad Z_2 = 1 - \frac{1}{(1 - \alpha)\, T} \sum_{t:\, L_t > \mathrm{VaR}_t} \frac{L_t}{\mathrm{ES}_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $E[n]$ | the breaks a right VaR should have; **How many (p)** is Kupiec's test of $n$ against it | count |
| $Z_2$ | Acerbi and Szekely's: 0 when the ES is right, below 0 when the losses beyond the VaR are more or deeper; **How deep (p)** | about −0.5 to 0.5 |

**Together (p)** is Christoffersen's: whether a break is likelier the period after a break.

**A sold piece's taxable shekels** (the units of one lot a sale took, first in first out), by the law:

$$
G = P - C, \qquad I = \hat C - C, \qquad T = \begin{cases} G - \min\big(\max(I, 0),\, G\big) & G \ge 0 \\ \min\big(G - \min(I, 0),\, 0\big) & G < 0 \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$ | the proceeds in shekels (a dollar sale at the sale day's Bank of Israel rate) | ₪ |
| $C$ | the lot's cost in shekels (a dollar lot at its buy day's rate) | ₪ |
| $\hat C$ | the cost moved to the sale: by the CPI for a shekel lot, the dollar cost times the sale day's rate for a dollar lot; $C$ itself with Settings › Tax's **Nominal** | ₪ |
| $G$, $I$ | the nominal gain and the inflation (or the dollar's move) on the cost | ₪ |
| $T$ | the taxable result: a real gain, or an allowed loss | ₪ |

**A tax year** nets its pieces to $N$ (a net loss from abroad is first spent on the year's dividends from abroad), then:
a loss carried in from earlier years against a positive $N$; a negative $N$ against the year's dividends taxed in Israel (when the dividend rate is at most 25 %), each returning its Israeli
tax $\text{refund} = \sum_k a_k\, d_k$; the rest carried forward only. On a dividend from abroad the tax withheld there is
credited whole against Israel's 25 % of what the loss left ([the formula](learn:tax-years#one-year)), so a loss gives back 25 % of
it until nothing is left to pay; the foreign tax above that is **Foreign tax left**. The estimated tax is the gains rate times what
is left taxable. What an Israeli fund or ETF paid out takes no loss. These are the rules **By the law**; Settings › Tax
has stricter and more lenient ones, and [Tax by year](learn:tax-years) has each rule's source.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $N$ | the year's taxable results netted, with the part of a loss abroad already spent on dividends abroad added back | ₪ |
| $a_k$ | the part of dividend $k$ the loss is set against | ₪ |
| $d_k$ | what a shekel of the loss gives back: the tax rate of a dividend taxed in Israel; from abroad 25 % while Israel's tax lasts, then 0 | fraction, 0 to 25 % |

**What a sale adds** is the year with it less the year without it, for one simulated sale, for a holding's **Tax if
sold**, for the whole portfolio and for each sale of the rebalancing plan:

$$
\text{tax}(s) = Y(\text{year} + s) - Y(\text{year}), \qquad Y = \text{gains tax} - \text{refund} + S, \qquad \text{net} = P - \max(\text{tax}(s), 0)
$$

$$
S = 3\,\% \cdot \big[(W + K - H)^+ - (W - H)^+\big] + 2\,\% \cdot (K - H)^+
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $Y$ | the year's tax on the real portfolio | ₪ |
| $S$ | the surtax the portfolio's capital income adds to the year; 0 while the year has no income typed | ₪ |
| $W$ | the year's income besides the portfolio (Settings › Tax): typed for it, or the last typed before it | ₪ a year |
| $K$ | the portfolio's capital income of the year: what is left taxable and the dividends no loss was set against | ₪ |
| $H$ | the surtax's yearly threshold | ₪721,560 in 2025 to 2027 |
| $P$ | the sale's proceeds less its fee | ₪ |

**The year-end list** turns this over: a holding at a loss saves $-\text{tax}(s)$ when all of it is sold, and the checked
ones together are one $s$. A loss is **at risk** by the share of the sold units whose symbol was bought again near the
sale:

$$
\text{at risk} = L \cdot \min(1, B / U)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $L$ | the taxable loss of the units sold at a loss | ₪ |
| $U$ | those units | units |
| $B$ | the units bought within the days of Settings › Tax before or after the sale, in any account, and still held after it; not what is left of the purchase being sold | units |

A unit bought again answers for one unit sold. Of the losses of one day, the largest a unit is matched first, whatever the
order the rows were typed in.

**The papers** of a lot sold with no Israeli tax withheld follow Form 1325, with $B$ the dollar's rise for a dollar lot and
the CPI's for a shekel one (the last index published before each day):

$$
C = A \cdot \max(1, B), \quad \text{gain} = (D - C)^+, \quad \text{advance} = \tau \cdot (\text{gains} - \text{losses used})^+
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $A$ | the lot's cost with its commission | ₪ |
| $D$ | its proceeds after the commission | ₪ |
| $\tau$ | the gains tax rate; the surtax is not in the advance | 25 % |

**A rule that speaks once** (the Risk tab's rules, each with its message on or off). After the check of day $t$ the items
told of are

$$
T_t = \{i \in T_{t-1} : x_i \ge L - b\} \cup \{i : x_i > L\}
$$

and a message is written for the items new in $T_t$: one on the crossing, and none again until a check found the number
below $L - b$.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_i$ | a rule's number for item $i$: a holding's weight, a sector's, a group's distance from its target | fraction; dollars for the US assets |
| $L$ | the rule's threshold | 20 % for one holding |
| $b$ | the band to go back through | 1 percentage point, at most $L/2$; $3,000 for the US assets |

**The US assets** are the dollar value of every share and fund whose issuer is American, in the accounts that hold
securities, against $60,000. **The idle cash's year** is the shekels waiting in those accounts times the Bank of Israel's
rate of the day, before tax.

**A past episode on today's holdings.** Every holding keeps today's shekels $v_j$ from the episode's first close and moves
by its real days, in its own currency and with the dollar's:

$$
V_t = c + \sum_j v_j \prod_{s \le t} g_{j,s} \big(1 + k_j (x_s - 1)\big), \qquad \text{change} = \frac{V_T}{V_0} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $g_{j,s}$ | holding $j$'s close with dividends on day $s$ over the day before; before its first bar, its stand-in's | about 1 |
| $x_s$ | the same of the dollar's official rate | about 1 |
| $k_j$ | the share of the dollar's move it carries | 1 for a dollar security, 0 for a shekel one |
| $c$ | the shekel cash, which earns nothing | ₪ |

A stand-in at a **beta** moves by $1 + \beta (g - 1)$, with $\beta$ the holding's slope on it over the months they share.

**A month's shock.** With $F$ the factors moved (SPY in dollars, the dollar in shekels) at $s$, a holding's month is its
mean in such months:

$$
E[r \mid r_F = s] = \mu + \Sigma_{\cdot F} \Sigma_{FF}^{-1} (s - \mu_F)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r$ | a holding's month in its own currency | fraction |
| $F$, $s$ | the factors moved, and by how much | −20 % for SPY |
| $\mu$, $\mu_F$ | the mean month of the holding, and of the factors | about 1 % |
| $\Sigma_{\cdot F}$, $\Sigma_{FF}$ | the covariance of the holding with the factors, and of the factors | per month |

They are read from the overlapping months of 21 weekdays of the last 20 years. In shekels the month is
$(1 + E[r])(1 + k\,x) - 1$, with $k$ as above and $x$ the dollar's move, and never below −100 %.

**The likeliest way to lose $L$.** Of all the scenarios $x$ with $w^\top x = -L$, the one at the least distance from the
average by how the holdings move together:

$$
x^* = \mu - \frac{w^\top \mu + L}{w^\top \Sigma\, w}\, \Sigma w, \qquad d = \frac{w^\top \mu + L}{\sqrt{w^\top \Sigma\, w}}, \qquad \text{chance} = \Phi(-d)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $L$ | the loss typed | 20 % |
| $w$ | each holding's share of what is measured; SPY and the dollar are there with a share of 0 | fraction, sum at most 1 |
| $\mu$, $\Sigma$ | the mean and the covariance of the overlapping months in shekels, times the months of the length | per 1, 3 or about 12 months |
| $d$ | how many deviations the loss is from the average | 0 to 4 |

A holding that would lose more than all of it stays at −100 %, and the rest is solved again.

**Hedging the dollar.** With $P$ the portfolio's month in shekels, $x$ the dollar's and $e$ the share of the portfolio that
carries it, the hedge that makes the variance of $P - h e x$ least, and the dollar's share of the variance, are

$$
h^* = \frac{\mathrm{Cov}(P, x)}{e\,\mathrm{Var}(x)}, \qquad \frac{e\,\mathrm{Cov}(P, x)}{\mathrm{Var}(P)}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$, $x$ | the portfolio's month in shekels, and the dollar's | fraction |
| $e$ | the share of the portfolio that carries the dollar's move | 0 to 1 |
| $h^*$ | the share of those dollars to hedge for the least variance, cut to 0 to 1 | fraction |

**What it costs.** Commissions, account fees and a conversion's loss against the official rate are in the ledger. A fund's
fee is not: the fund takes a little of it out of its price every day. From the value $V_t$ after the fee, a yearly fee $f$ took
on the day $t$

$$
c_t = V_t\left[(1 - f)^{-1/365.25} - 1\right]
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V_t$ | the fund's value at the close of day $t$ | ₪ |
| $f$ | its yearly fee, today's for every year | fraction, 0.0003 to 0.02 |
| $c_t$ | what the fee took that day; a year's cost is their sum | ₪ |

An account valued by its balances has the same line with its basket's management fee, and the fee of each deposit.

## Defaults

- **What it costs:** the funds' fees are the app's suggestions, marked **Not checked**, until you confirm or type them; one
  with no suggestion is not known, and is not counted as 0.
- **Stress:** SPY 20 % down in a month, the dollar following it; the relations from the last 20 years of months, and two
  years at least. A second row reads SPY's worst fifth of the months.
- **What would lose this much:** 20 % of the portfolio over a year.
- **The VaR on the past:** since 2000 with the stand-ins. A close with less than half of the shekels measured is not tested,
  and a verdict needs five expected breaks.
- **A stand-in:** the index a fund tracks; a US share's sector ETF; the TA-125 at the holding's beta for a security in
  shekels; SPY at the holding's beta for the rest. An episode needs half of the securities measured.
- **The apartment under stress:** at today's value (0 %).
- **Messages:** on for the largest holding, the US assets and the ledger's health; off for the others. Once a day, half an
  hour after New York's close, by the closes. Telegram is off.
- **The band:** 1 percentage point (Settings › Portfolio, 0 to 20), at most half the threshold, so that a
  distance from a target, which is never below 0, can come back; 5 % of the $60,000 for the US assets.
- **A typed balance or price is old** after 90 days; a last close after 7.
- **The half-year advance's losses:** By the guidance; Today reminds 30 days before the report.
- **An account's withholding:** by its currency, a shekel account's tax withheld and a dollar account's not.
- **A loss bought back:** within 7 days before or after the sale; counted and marked (By the law), counted (Lenient) or
  not counted (Strict).
- **The year-end list** shows a saving of at least ₪100 that is above the sale's fee.
- **The surtax:** not counted until an income is typed (Settings › Tax), and then from its year on, an empty year by the last one before it.
- **The day's VaR** leaves out a holding whose prices you typed, or whose prices stopped, and names it. The **Hybrid**
  estimator of Settings › Quant is Ledoit-Wolf here, since a day in shekels has no high or low.
- **VaR level:** 95 % (Settings › Portfolio, 80 to 99.9).
- **Warnings** (Settings › Portfolio): one holding above 20 %, one currency above 70 %, one sector above 40 %, one
  holding's share of the VaR above 30 %, the five largest together above 60 %, a group more than 5 percentage points from
  its target.
- **The tax base:** by the law (the CPI or the dollar); **Nominal** taxes the nominal gain.
- **The rates:** the gains and dividend rates of Settings › Tax (25 % each).
- **The loss rules:** By the law (Settings › Tax).
- **A security's issuer:** the app's suggestion, marked **Not checked**, until you set it: a symbol in shekels is Israeli,
  one in dollars American unless its Tel Aviv twin is in the app's list. The common foreign funds (VOO, CSPX.L) are
  foreign in either currency, those of London Irish.

## Worked example

**Component VaR.** Two holdings, 60 % and 40 %, with daily volatilities of 2 % and 1 %, a correlation of 0.5 and no
mean:

- $w^\top \Sigma w = 0.6^2 \cdot 0.0004 + 0.4^2 \cdot 0.0001 + 2 \cdot 0.6 \cdot 0.4 \cdot 0.5 \cdot 0.02 \cdot 0.01 = 0.000208$,
  so the portfolio's daily volatility is 1.44 %;
- $\mathrm{VaR}_{95\%} = 1.645 \times 1.44\,\% = $ **2.37 %** of the value a day;
- the parts: **1.92 %** and **0.46 %**, so the first holding carries **80.77 %** of the VaR on 60 % of the value,
  and the warning *one holding's share of the VaR above 30 %* is on.

**A test.** 250 days at 95 %: 12.5 breaks are expected. 20 breaks have a p of **0.044**: too low, by a little. 18 have
**0.13**: it holds. 6 have **0.037**: too high.

**The likeliest way to lose 15 % in a year.** 60 % in shares (10 % a year on average, a deviation of 16 %) and 40 % in bonds
(3 % and 4 %), their correlation 0.2:

- $\Sigma w = (0.015872,\ 0.001408)$ and $w^\top \Sigma w = 0.010086$, so the portfolio's deviation is 10.04 % and its mean
  7.2 %;
- $(0.072 + 0.15) / 0.010086 = 22.01$, so the shares lose $0.10 - 22.01 \times 0.015872 = $ **−24.93 %** and the bonds
  $0.03 - 22.01 \times 0.001408 = $ **−0.10 %**: $0.6 \times 24.93 + 0.4 \times 0.10 = 15\,\%$;
- it is $0.222 / 0.1004 = $ **2.21** deviations away, a chance of **1.35 %** a year.

**A shekel lot.** Bought for ₪10,000, sold for ₪12,000, the CPI up 3 % between: $G = 2{,}000$, $I = 300$,
$T = 2{,}000 - 300 = $ **₪1,700** taxable, ₪425.00 at 25 %. Sold for ₪9,500 instead: $G = -500$, and the loss stays
nominal, **−₪500**.

**A dollar lot.** $1,000 bought at ₪3.70 (cost ₪3,700), sold for $1,200 at ₪3.50: $P = 4{,}200$, $\hat C =
1{,}000 \times 3.50 = 3{,}500$, so $G = 500$, $I = -200$, and $T = $ **₪500**: the dollar's fall gives no relief on a
gain, and the gain is in shekels, less than the $200 at ₪3.50.

**A year with a loss and a dividend.** The year's sales net −₪3,000, and a shekel dividend of ₪4,000 was taxed 25 %:
the loss is set against ₪3,000 of the dividend, **₪750** of its tax comes back, nothing is carried forward.

**A loss on an American share beside an Israeli gain.** ₪10,000 lost in New York, ₪10,000 gained in Tel Aviv, and an
American dividend of ₪4,000 with 25 % withheld there: ₪4,000 of the loss are spent on the dividend, which gives
nothing back, so ₪4,000 of the gain are taxed: **₪1,000**.

**A sale after a loss.** This year already lost ₪4,000 in sales. A sale with a taxable gain of ₪10,000 and ₪29,990
after its fee adds 25 % of ₪6,000, **₪1,500**, not ₪2,500, and leaves **₪28,490**.

**Two losses at the year's end.** This year already gained ₪20,000. One holding is ₪12,000 below its cost and another
₪15,000: alone they would save **₪3,000** and **₪3,750**. Together they save **₪5,000** and not ₪6,750, since the year has
₪20,000 to set them against; the other **₪7,000** of loss is carried on. If half of the second holding's units were
bought again near the sale, ₪7,500 of its loss is at risk, and without it that holding saves **₪1,875**.

**A half-year's advance.** At a broker abroad, January to June gained ₪17,600 and lost ₪28,900: no advance, and ₪11,300 of
loss are left. July to December gained ₪61,100: the net is ₪49,800, and the advance **₪12,450**. By **Strict** the first
half-year's loss is not counted: **₪15,275**. An Israeli bank's unused loss of ₪13,700 would take **₪3,425** off, with the
assessing officer's approval.

**The surtax.** A yearly income of ₪700,000 and a gain of ₪100,000: ₪78,440 of it are above ₪721,560, so the sale adds
**₪2,353.20** on top of the ₪25,000. With an income already above the threshold, all of the gain pays the 3 %: ₪3,000.

**A rule at 20 % with a band of 1 point.** One holding's weight at six closes: 19.5 %, 20.4 %, 19.6 %, 20.2 %, 18.9 %,
20.1 %. Two messages: at **20.4 %** and at **20.1 %**. At 19.6 % the rule is not armed again, so 20.2 % is quiet; 18.9 % is
below 19 % and arms it.

**US assets.** $45,000 of an American share and $17,000 of an American ETF are **$62,000**, above $60,000: one message.
$5,000 of cash at a US broker is shown beside them and not added. The next message can come only after a check below
**$57,000**.

**Idle cash.** ₪50,000 waiting, with the Bank of Israel's rate at 4 %: a year of it is **₪2,000** before tax.

**An episode.** ₪50,000 of SPY and ₪50,000 of shekel cash. SPY falls 40 % and the dollar rises 10 %: SPY in shekels is
$0.6 \times 1.1 = 0.66$, so ₪33,000 are left of it, and the portfolio is at ₪83,000, **−17 %**.

**A shock.** SPY −20 % in a month, and the dollar rose 5 % on average in such months. A dollar share with a beta of 0.9 falls
18 %, and in shekels $0.82 \times 1.05 - 1 = $ **−13.9 %**.

**A hedge.** SPY at 16 % a year, the dollar at 9 %, their correlation −0.3, all of it in dollars. $\mathrm{Cov}(P, x) =
0.16 \times 0.09 \times (-0.3) + 0.09^2 = 0.00378$, so $h^* = 0.00378 / 0.0081 = $ **46.67 %**. Not hedged: **15.83 %**
a year. All hedged: **16 %**. At 46.67 %: **15.26 %**. The dollar is **15.08 %** of the variance.

**A fund's fee.** ₪100,000 all year in a fund with a fee of 0.0945 %: each day takes about 26 agorot, **₪94.48** in 365 days.
No row of the ledger shows it, and your return is after it.

## How to read it

- **What it costs** beside the tax: a cost is paid in a bad year too, and it is the part you can choose. Compare its share
  with the return you expect.
- **A message** says that a number crossed a line you set, not that something should be sold.
- **US assets above $60,000** is about an estate, not about the yearly tax: the executor of a person who is not a US
  citizen or resident files a US return (Form 706-NA) when the US assets at death are above it. "Not confirmed" is a
  country the app guessed: confirm it in Income & tax's securities.
- **Ledger health** comes first: a missing split, an old price or cash below 0 makes every other number here wrong.
- **An episode is not a forecast.** It says what the days of 2008 would do to what you hold now. The next crisis has other
  days.
- **On stand-ins** near 100 % means the number is of the indexes behind your holdings more than of the holdings.
- **The two rows of a shock** apart from each other: in SPY's worst months your holdings moved together more, or less, than
  usual. Take the worse of the two.
- **A dollar's part of the variance below 0**: the dollar tended to rise when the holding fell. Hedging it would have
  made the shekel value less steady.
- **A tax below 0** is what a loss saves of the year's other tax. It is worth nothing in a year with nothing to save, and
  then the loss is carried.
- **Tax if sold does not add up** over the holdings: each is alone, and one holding's loss would be set against
  another's gain. Net worth has the tax of selling everything together.
- **VaR 2 %** is a day the portfolio should lose more than 2 % about once in twenty trading days, if the window's
  behaviour holds. The **historical** one, from the window's own days rescaled to today's volatility, does not
  assume a Normal shape.
- **On the past** says whether to believe the number. **Too low**: it was broken too often, so think of a larger one. **Too
  high**: the risk was smaller than it said. **ES too low**: the bad periods were worse than its average of them.
- **Breaks come together** when the number is slow to follow a market that turned wild: after one break expect another.
- **One failure among many tests** is what luck gives: a right VaR fails one in twenty.
- **The likeliest scenario** is not a forecast, and it is not the only way. Look at which holding carries most of it.
- **The formula's chance far below the history's**: real crashes are commoner than a Normal law has them. Believe the
  history, as far as it goes: a few separate times in 25 years.
- A component far above its weight is where to look first: a volatile holding, or one moving with the rest.
- **At risk** is not refused: the assessing officer looks at why the sale was made (section 86), and no official text
  found names a number of days.
- The tax table is an estimate to plan with (marked **Estimated**), not a report to the Tax Authority.

## Limits

- A holding with no bars, a fund with no basket, or a history shorter than the window is left out of the VaR and
  listed.
- The day's VaR reads days, and Tel Aviv closes before New York opens, so it understates how a Tel Aviv holding falls with
  American ones. The week's, the month's and the Stress tab read longer periods for that reason.
- A month's VaR can hardly be tested: 1,000 trading days have about 50 months, and two or three breaks are expected.
- Since 2000 the test is of today's holdings, chosen knowing how they did. The portfolio as it was has no such luck in it,
  but it is short, a period's own trades are not in it, and a fund enters by today's basket.
- The reverse stress takes the holdings' joint moves as Normal, with the relations of 20 years: in a crash they fall together
  more than that.
- A stress is of a buy and hold with no trade, deposit or tax. A stand-in is another security: it has none of the
  holding's own bad news. The Tel Aviv indices have no dividends in them. The mean in a month like that is not the worst
  such month.
- A hedge's cost (the gap between the two interest rates, a hedged fund's fee) is not counted.
- A simulated sale is at one price: no spread and no move while selling. January's is at today's price, dollar rate
  and index, with no dividends assumed.
- The surtax of a year is only as right as the income typed for it: a year left empty takes the last one before it. Its
  arithmetic is the Tax Authority's booklet and yearly guide, not the statute's text.
- The costs are not all of them: the spread between the buying and the selling price is not known, a fund's fee is read as
  today's in the earlier years too, and a Tel Aviv fund's variable fee is left out. The commissions and fees in the profit of
  Decisions are the same shekels, not more.
- The papers file and pay nothing. A lot bought before 2006 has rules of its own that are not computed. The lines of
  Form 1324 are the form's of 2025, with no credit computed beside them, and a bond's coupon is not told apart from interest
  on cash.
- Not modelled: the foreign tax a year leaves credited in a later one, a substantial shareholder's rate, the yearly return a
  carried loss needs, and a bank's own set-off; the conversion spread of a bank.

- The US assets are only what is in this ledger: the employer's shares and accounts not typed here are not counted. An
  ETF is counted by the country of its issuer: one domiciled in Ireland is generally described as not a US asset, by
  advisers and not by an official page that names it. Whether a US broker's cash counts is disputed, so it is shown
  and not added; US bonds, mostly exempt, are not told apart from other US securities.
- The ledger's splits are Yahoo's as of the last daily check, and a symbol Yahoo does not know has none.

## Where it comes from

- What it costs (`backend/app/ledger/costs.py`) and the suggested fees with their sources
  (`backend/config/fund_fees.toml`): ADR 0238 (RM8).
- A week's and a month's VaR and the tests (`backend/app/ledger/tail.py`), and the likeliest way to lose an amount
  (`backend/app/ledger/reverse.py`): ADR 0236 (RM6). The three tests are those of [Value at risk](learn:value-at-risk):
  Kupiec (1995), Christoffersen (1998), Acerbi and Szekely (2014).
- The Stress tab (`backend/app/ledger/stress.py`): ADR 0232 (RM5). The episodes' dates are the Planner's
  (`backend/app/planner/crises.py`); the conditional mean is the multivariate Normal's, the least squares of a month on the
  factors.
- The rules that speak, the US assets and the ledger's health (`backend/app/ledger/guard.py`): ADR 0228 (RM4). The $60,000 and
  "shares of US companies wherever they are held": the IRS' pages on the
  [estate tax for nonresidents](https://www.irs.gov/businesses/small-businesses-self-employed/estate-tax-for-nonresidents-not-citizens-of-the-united-states)
  and the [instructions of Form 706-NA](https://www.irs.gov/pub/irs-pdf/i706na.pdf); the cash:
  [Moss Adams](https://www.mossadams.com/articles/2025/10/us-gift-and-estate-taxes-for-non-us-persons).
- `backend/app/ledger/risk.py` over `app.analysis.portfolio_risk` (QB2), `backend/app/ledger/tax.py` over the
  Planner's `capital_gains.taxable` and `settle`; ADR 0194 (XY14, XY15).
- Component VaR as in Jorion, *Value at Risk* (Euler allocation); the taxable result by sections 88 to 94 of the
  Income Tax Ordinance and the Tax Authority's circular 10/2025 for a dollar security (the Planner's sources).
- A sale tried out and the value if sold (`backend/app/ledger/sale.py`, `tax.Taxed.added`), the surtax: ADR 0218 (RM1),
  by the Tax Authority's 2026 deductions booklet and its guide to the 2025 yearly return.
- The year-end list and a loss bought back (`backend/app/ledger/year_end.py`, `bought_back.py`): ADR 0222 (RM2); first in,
  first out by regulation 5 of the 2002 regulations on the capital gain of traded securities.
- The papers and the advance (`backend/app/ledger/advance.py`): ADR 0225 (RM3), by section 91(d), Form 1325 and its notes,
  and the Tax Authority's instruction 5/2025.
- The year's losses by source, the securities' issuers (`backend/app/ledger/securities.py`) and Settings › Tax: ADR 0216
  (RM0).
