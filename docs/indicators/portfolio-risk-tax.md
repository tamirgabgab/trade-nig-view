# The real portfolio's risk and tax

The Portfolio page's **Risk** tab says how much the portfolio could lose in a bad day and which holding carries that
risk; its **Income & tax** tab estimates the capital-gains tax of each year from the lots you sold, with the
set-offs Israel allows.

## What it answers

*"How much could I lose tomorrow on a bad day, and who is to blame?"* and *"What tax do my sales of this year owe,
after the losses and the dividends set off?"* Both read the same positions and lots as the other tabs.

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
tax $\text{refund} = \sum_k a_k\, d_k$; the rest carried forward only. The estimated tax is the gains rate times what
is left taxable. What an Israeli fund or ETF paid out takes no loss. These are the rules **By the law**; Settings › Tax
has stricter and more lenient ones, and [Tax by year](learn:tax-years) has each rule's source.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $N$ | the year's taxable results netted, with the part of a loss abroad already spent on dividends abroad added back | ₪ |
| $a_k$ | the part of dividend $k$ the loss is set against | ₪ |
| $d_k$ | Israel's rate on dividend $k$ (what Israel kept after the credit for tax withheld abroad) | fraction, 0 to 25 % |

## Defaults

- **VaR level:** 95 % (Settings › Portfolio, 80 to 99.9).
- **Warnings** (Settings › Portfolio): one holding above 20 %, one currency above 70 %, one sector above 40 %, one
  holding's share of the VaR above 30 %, the five largest together above 60 %.
- **The tax base:** by the law (the CPI or the dollar); **Nominal** taxes the nominal gain.
- **The rates:** the gains and dividend rates of Settings › Tax (25 % each).
- **The loss rules:** By the law (Settings › Tax).
- **A security's issuer:** the app's suggestion, marked **Not checked**, until you set it: a symbol in shekels is Israeli,
  one in dollars American unless its Tel Aviv twin is in the app's list.

## Worked example

**Component VaR.** Two holdings, 60 % and 40 %, with daily volatilities of 2 % and 1 %, a correlation of 0.5 and no
mean:

- $w^\top \Sigma w = 0.6^2 \cdot 0.0004 + 0.4^2 \cdot 0.0001 + 2 \cdot 0.6 \cdot 0.4 \cdot 0.5 \cdot 0.02 \cdot 0.01 = 0.000208$,
  so the portfolio's daily volatility is 1.44 %;
- $\mathrm{VaR}_{95\%} = 1.645 \times 1.44\,\% = $ **2.37 %** of the value a day;
- the parts: **1.92 %** and **0.46 %**, so the first holding carries **80.77 %** of the VaR on 60 % of the value,
  and the warning *one holding's share of the VaR above 30 %* is on.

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

## How to read it

- **VaR 2 %** is a day the portfolio should lose more than 2 % about once in twenty trading days, if the window's
  behaviour holds. The **historical** one, from the window's own days rescaled to today's volatility, does not
  assume a Normal shape.
- A component far above its weight is where to look first: a volatile holding, or one moving with the rest.
- The tax table is an estimate to plan with (marked **Estimated**), not a report to the Tax Authority.

## Limits

- A holding with no bars, a fund with no basket, or a history shorter than the window is left out of the VaR and
  listed.
- The rebalancing plan's tax sees each sale alone: not the earlier sales of the same year and not the loss carried.
- Not modelled: the surtax, the tax withheld abroad above Israel's, a substantial shareholder's rate, the yearly return a
  carried loss needs, and a bank's own set-off; the conversion spread of a bank.

## Where it comes from

- `backend/app/ledger/risk.py` over `app.analysis.portfolio_risk` (QB2), `backend/app/ledger/tax.py` over the
  Planner's `capital_gains.taxable` and `settle`; ADR 0194 (XY14, XY15).
- Component VaR as in Jorion, *Value at Risk* (Euler allocation); the taxable result by sections 88 to 94 of the
  Income Tax Ordinance and the Tax Authority's circular 10/2025 for a dollar security (the Planner's sources).
- The year's losses by source, the securities' issuers (`backend/app/ledger/securities.py`) and Settings › Tax: ADR 0215
  (RM0).
