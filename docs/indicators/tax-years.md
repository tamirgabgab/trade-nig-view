# Tax by year

The Market tab can tax a plan once, when everything is sold, or **every year, as the law does**: each year's sales
are taxed when the year ends, a loss is set against the same year's gains and dividends, and what is left is carried
to the next years. This page is the rules the planner follows, where each comes from, and what it leaves out. Every
rule was read from the Israel Tax Authority's own documents on 2026-12-03. It is a model to start from, not tax
advice.

## What it answers

*"I rebalance every year and pay the tax on the way. How much less do I end with than if I sold only at the end, and
what happens to a bad year's loss?"*

Taxed once, the tax of a lifetime is paid on the last day, and the money that would have paid it earlier keeps
growing. Taxed every year, the tax leaves the account as it is earned, and a loss saves tax only against the gains
that come after it. The table **Tax by year** shows each year: what was sold at a gain or a loss, the carried loss
it used, the tax, the dividends and the loss carried on.

## Formula

### One sale

A sale of the units of one lot (a *piece*) has proceeds $P$ after the sell commission, an original cost $C$ with its
buy commission, and that cost indexed to the day of the sale, $\hat C = C \cdot I_s / I_b$. Its nominal result and
its inflationary amount are

$$
G = P - C, \qquad A = \hat C - C
$$

and by the law its taxable result is

$$
x = \begin{cases} G - \min\big(\max(A, 0),\ G\big) & G \ge 0 \\ \min\big(G - \min(A, 0),\ 0\big) & G < 0 \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$ | what the piece's units are sold for, after the sell commission | ₪ |
| $C$ | what they cost, with the buy commission | ₪ |
| $I_b$, $I_s$ | the index on the day of the purchase and of the sale: the CPI for a shekel asset, the USD/ILS rate for a dollar one | — |
| $\hat C$ | the cost indexed to the sale | ₪ |
| $G$ | the nominal gain (negative: a loss) | ₪ |
| $A$ | the inflationary amount (negative when the index fell) | ₪ |
| $x$ | the taxable result: a real gain, or an allowed loss | ₪ |

So a gain is taxed on its real part and never turns into a loss; a loss is the nominal one; and a fall of the index
(a dollar that weakened) is not a loss. The units of an asset are sold **first in, first out**.

### One year

A year's pieces sum to $R = \sum x$. With a loss $L$ carried from the years before:

$$
T = \tau \cdot \max(R - L,\ 0)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $R$ | the year's net result, its gains and losses together | ₪ |
| $L$ | the loss carried from earlier years (nominal, not indexed) | ₪ |
| $\tau$ | the capital-gains rate | 25 % |
| $T$ | the year's capital-gains tax | ₪ |

When $R < 0$ the loss is set first against the same year's dividends taxed at no more than 25 %, which returns their
tax, and the rest is carried on: $L' = L + |R| - D_{\text{set off}}$. A carried loss is set against capital gains
only, never against a later year's dividends. The tax is paid by selling a share $\psi$ of every asset on the year's
last month end, and that sale's own pieces belong to the same year.

## Worked example

**The circular's dollar security** (Income Tax Circular 10/2025, its annex). $1,000 of a security bought at 3.4 ₪/$
costs ₪3,400.

| Sold for | Rate | $P$ | $G$ | $A$ | $x$ |
|---|---|---|---|---|---|
| $1,200 | 3.7 | 4,440 | 1,040 | 300 | 740 |
| $800 | 3.7 | 2,960 | −440 | 300 | −440 |
| $800 | 5.0 | 4,000 | 600 | 1,600 | 0 |

Bought at 3.7 instead (₪3,700):

| Sold for | Rate | $P$ | $G$ | $A$ | $x$ |
|---|---|---|---|---|---|
| $1,200 | 3.4 | 4,080 | 380 | −300 | 380 |
| $900 | 3.4 | 3,060 | −640 | −300 | −340 |

**A loss carried on.** A year sells at a loss of ₪3,000 and receives ₪1,000 of dividends taxed at 25 %: the loss
returns ₪250 of their tax and ₪2,000 is carried. The next year gains ₪5,000: its tax is
$0.25 \cdot (5{,}000 - 2{,}000) =$ ₪750.

## How to read it

- **Once, when everything is sold** is the Market tab's default, and every number it showed before is unchanged.
- **Every year, as the law does (losses carried)** matters when something is sold before the end: the account fees (sold month by month), a
  yearly rebalance, or a year's tax itself. Without any sale before the end and without a loss, the two give the same
  answer.
- **Rebalance to the weights every year (with the tax by year)** sells what grew above its weight and buys what fell below it on each year's last month
  end, and is a choice of the tax by year only.
- **By the law (CPI for ₪ assets, USD/ILS for dollar ones, capped)** indexes a shekel asset by the CPI and a dollar asset by the exchange rate, with the caps above. The
  other bases index every lot without the caps.
- **Withheld %** on an asset is the tax a foreign country keeps from its dividends: Israel credits it up to its own,
  so the dividend loses the larger of the two rates.
- **Count a loss as a tax shield** is the simple version: the tax is $\tau$ times the gain even when the gain is
  negative, so a loss left at the end counts as money. The law does not pay a loss out; the page says so.
- **Withdraw** takes a plan taxed every year after its last year's tax is paid, with the loss it carries.

## Where it comes from

- **The rate and the dividend rate**: 25 % for an individual (30 % for a substantial shareholder), the Israel Tax
  Authority's 2025 annual-return guide, chapter 4
  ([PDF](https://www.gov.il/BlobFolder/generalpage/income-tax-guide-knowyourright/he/Guides_IncomeTax_da-2025.pdf)).
- **A loss is nominal, a carried loss is not indexed, the order of set-off, no carry-back**: Income Tax Circular
  10/2025 (2025-11-27), sections 1.1, 2.1, 2.2, 3.3, 4.1, 4.3 and 6.1
  ([PDF](https://www.gov.il/BlobFolder/policy/professional-directives-271125-1/he/IncomeTax_professional-directives-271125-1.pdf)).
- **The exchange rate as the index, and its four examples** (the Moses ruling): the same circular's annex.
- **An inflationary amount above the gain counts only up to it**: form 1399 for 2025, note 18
  ([PDF](https://www.gov.il/BlobFolder/service/reporting-and-payment-2025-annual-tax-report-for-individuals/he/Service_Pages_Income_tax_annual-report-2026_itc1399y-acc.pdf)).
- **First in, first out**: Income Tax Circular 22/2002, 1.5.1, written for the 2003 reform
  ([PDF](https://www.gov.il/BlobFolder/policy/income-tax-professional-inst-22-2002/he/Policy_IncomeTaxInst_hoz22-2002.pdf)).
  No current text was found: **Chosen by the user (2026-12-04), not confirmed officially.**
- **The surtax** (not modelled): the 2026 withholding booklet
  ([PDF](https://www.gov.il/BlobFolder/generalpage/income-tax-monthly-deductions-booklet/he/generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-2026.pdf)).

The statute itself (the Income Tax Ordinance's sections 88, 91, 92 and 125B) was not read: the circulars and the
form paraphrase and apply it. The code keeps each rule with its source and date in `app/planner/capital_gains.py`.

## Limits

- **Not modelled**: the surtax (3 % above ₪721,560 a year and 2 % more on capital income), a foreign loss set first
  against foreign gains (here a year's losses are one pool), a substantial shareholder's 30 %, the annual return a
  carried loss needs, and a bank's own set-off within the year.
- **The order of set-off is fixed.** The law lets the taxpayer choose it; the planner always sets a loss against the
  same year's gains, then its dividends, then carries it.
- **The year's tax is paid on its last month end**, by a sale of every asset in its weight, with the sell
  commission. A tax larger than the account is left unpaid and taken off the end value.
- **A loss in a falling currency** ($G < 0$, $A < 0$, $|G| < |A|$) is in none of the circular's examples: the
  planner counts it as 0.
- **The tax shield** is a simplification for comparisons, not a rule of the law.
- **A deposit's row**, when the account is taxed every year, is its shares of the account, bought at the account's
  value on the day the deposit joins it: a tax sale or a rebalance mixes the lots, so a deposit's own value is not
  kept apart. The rows sum to the account.
