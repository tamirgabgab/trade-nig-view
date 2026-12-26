# Tax by year

The Market tab can tax a plan once, when everything is sold, or **every year, as the law does**: each year's sales
are taxed when the year ends, a loss is set against the same year's gains and dividends, and what is left is carried
to the next years. The real portfolio's **Income & tax** tab settles its years by the same code. This page is the
rules both follow, where each comes from, and what they leave out. The rules were read from the Israel Tax
Authority's own documents on 2026-12-03, and those of a loss from abroad and of a fund's payout, with the statute's
sections, on 2026-12-21, and those of the credit for tax withheld abroad on 2026-12-24. It is a model to start from, not tax advice.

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
only, never against a later year's dividends.

**A loss from abroad comes first.** With $R_a$ the net result on assets abroad, $R_i$ on Israeli ones and $D_a$ the
year's dividends from abroad, a net loss abroad is spent on $D_a$ before it reaches an Israeli gain:

$$
R = R_i + R_a + S, \qquad S = \min\big(\max(-R_a, 0),\ D_a\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $R_a$, $R_i$ | the year's net result on assets abroad, and on Israeli ones | ₪ |
| $D_a$ | the year's dividends from abroad, before tax | ₪ |
| $S$ | the part of the loss abroad spent on them | ₪ |

An asset is **abroad** when its issuer is: a share of an Israeli company that trades
in New York is Israeli, and so is its dividend. **What an Israeli fund or ETF paid out takes no loss**: the circular
keeps a mutual fund's payouts out of the set-off. A bank may do otherwise in its own set-off.

**The tax withheld abroad is credited whole.** The set-off comes before the credit, so Israel's tax on the year's
dividends from abroad is its rate on what the losses left of them, less all the tax withheld there, and never below 0:

$$
T_a = \Big(d \cdot (D_a - S) - F\Big)^+, \qquad E = \Big(F - d \cdot (D_a - S)\Big)^+
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $d$ | the dividend rate | 25 % |
| $S$ | here, all of the loss set against the dividends from abroad, an Israeli one too | ₪ |
| $F$ | the tax withheld abroad on them, of each dividend at most $d$ | ₪ |
| $T_a$ | what Israel takes of them; what was already paid above it comes back | ₪ |
| $E$ | the foreign tax with no Israeli tax left to stand against: it can be credited in the five years after | ₪ |

So a shekel of loss gives back 25 agorot while Israel still takes something, and nothing after that. With 25 % withheld
abroad it gives nothing back from the start, and all of it goes to $E$. The real portfolio shows $E$ as **Foreign tax
left**, and no later year uses it here. A stricter rule in Settings › Tax credits only the foreign tax on the part of each
dividend the losses left: $T_a = (d - f)(D_a - S)$ with $f$ the rate withheld there, and $E$ is not counted.

The tax is paid by selling a share $\psi$ of every asset on the year's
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

**A loss from abroad, and a fund's payout.** Three years, by the law and by the lenient rules (one pool). The dividend
from abroad had 25 % withheld there, the fund's payout 25 % in Israel:

| The year | By the law | Lenient |
|---|---|---|
| ₪10,000 lost on an American share, ₪10,000 gained on an Israeli one, ₪4,000 of American dividends | ₪4,000 of the loss go to the dividend, so ₪4,000 of the gain are taxed: **₪1,000** | the loss covers the gain: **₪0** |
| ₪10,000 lost on an American share, ₪4,000 of American dividends | **₪6,000** carried on | **₪10,000** carried on |
| ₪5,000 lost, ₪5,000 paid out by an Israeli fund | nothing comes back, **₪5,000** carried on | **₪1,250** come back, nothing is carried |

**A dividend with less than 25 % withheld abroad.** ₪10,000 from abroad with ₪1,500 withheld there, and a loss from
abroad in the same year:

| The loss | Left of the dividend | 25 % of it | Israel's tax, by the law | Foreign tax left | Israel's tax, by the stricter rule |
|---|---|---|---|---|---|
| ₪0 | ₪10,000 | ₪2,500 | **₪1,000** | ₪0 | ₪1,000 |
| ₪2,000 | ₪8,000 | ₪2,000 | **₪500** | ₪0 | ₪800 |
| ₪4,000 | ₪6,000 | ₪1,500 | **₪0** | ₪0 | ₪600 |
| ₪7,000 | ₪3,000 | ₪750 | **₪0** | ₪750 | ₪300 |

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
- **Settings › Tax** sets what a year does with its losses: **By the law** (this page), **Strict** (a loss counts
  against the same year's gains only; or, with **Set losses against gains** off, not at all), **Lenient** (one pool,
  a fund's payouts too, and no loss spent where no tax comes back), or each rule on its own. The order never changes: strict never
  shows less tax in a year than the law with the same loss carried in. A run says which rules it used.
- **Withdraw** takes a plan taxed every year after its last year's tax is paid, with the loss it carries. Its own
  sales are monthly: a month's loss lowers the tax of the months after it, unless Settings › Tax carries no loss (then
  of its own year only) or sets none off.

## Where it comes from

- **The rate and the dividend rate**: 25 % for an individual (30 % for a substantial shareholder), the Israel Tax
  Authority's 2025 annual-return guide, chapter 4
  ([PDF](https://www.gov.il/BlobFolder/generalpage/income-tax-guide-knowyourright/he/Guides_IncomeTax_da-2025.pdf)).
- **A loss is nominal, a carried loss is not indexed, the order of set-off, no carry-back**: Income Tax Circular
  10/2025 (2025-11-27), sections 1.1, 2.1, 2.2, 3.3, 4.1, 4.3 and 6.1
  ([PDF](https://www.gov.il/BlobFolder/policy/professional-directives-271125-1/he/IncomeTax_professional-directives-271125-1.pdf)).
- **A loss from abroad first, a loss carried only after its year's set-offs, no set-off against a fund's payouts, the
  set-off before the foreign tax credit**: the same circular, sections 3.7, 3.8, 4.2, 6.1 and 6.3.
- **The tax withheld abroad**: the Income Tax Ordinance, sections 199 (the income is after the losses set against it),
  200 and 204(b) (credited up to Israel's tax on income at a special rate) and 205A(a) (the excess, in the five years
  after, linked to the CPI), in the copy below. That the whole of it stands against what a loss left is the example of
  Income Tax Circular 26/2002, section 5.2, and that one ceiling holds for all of a source's income at a special rate is its
  4.1.2 ([PDF](https://www.capitax.co.il/Attachments/262002.pdf), as a tax firm keeps it). The example is of a company
  that lost on rent and earned royalties, not of a person's dividends.
- **An Israeli company's share is an Israeli asset wherever it trades**: the Income Tax Ordinance, section
  89(b)(3)(c), and the loss from abroad in section 92(a)(3)
  ([PDF](https://www.btl.gov.il/Laws1/02_0103_000000.pdf), the National Insurance Institute's copy).
- **The exchange rate as the index, and its four examples** (the Moses ruling): the same circular's annex.
- **An inflationary amount above the gain counts only up to it**: form 1399 for 2025, note 18
  ([PDF](https://www.gov.il/BlobFolder/service/reporting-and-payment-2025-annual-tax-report-for-individuals/he/Service_Pages_Income_tax_annual-report-2026_itc1399y-acc.pdf)).
- **First in, first out**, unless the seller proves to the assessing officer which units were sold: regulation 5 of the
  2002 regulations on the capital gain of traded securities
  ([PDF](https://www.btl.gov.il/Laws1/02_0103_100223.pdf), the National Insurance Institute's copy, read 2026-12-22), and
  Income Tax Circular 22/2002, 1.5.1
  ([PDF](https://www.gov.il/BlobFolder/policy/income-tax-professional-inst-22-2002/he/Policy_IncomeTaxInst_hoz22-2002.pdf)).
- **The surtax** (only in Compare's [constant rates](learn:constant-rates)): the 2026 withholding booklet
  ([PDF](https://www.gov.il/BlobFolder/generalpage/income-tax-monthly-deductions-booklet/he/generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-2026.pdf)).

Of the statute itself, sections 89, 92, 125B1, 199, 200, 204(b) and 205A were read (2026-12-21 and 2026-12-24); for the rest the circulars and the form
paraphrase and apply it. The code keeps each rule with its source and date in `app/planner/capital_gains.py`.

## Limits

- **Not modelled**: the surtax (3 % above ₪721,560 a year and 2 % more on capital income; Compare's
  [constant rates](learn:constant-rates) can add it), the foreign tax one year
  leaves credited in a later one (section 205A), a substantial shareholder's 30 %, the annual return a
  carried loss needs, and a bank's own set-off within the year.
- **Tax withheld abroad above the dividend rate** counts nowhere, not in the credit and not in what is left. A tax above
  what a treaty allows is no credit (circular 26/2002, 2.3.3) but is claimed back from the country that took it, and the
  app does not know the treaties. A dividend with 30 % withheld is read as one with 25 %.
- **The tax typed on a dollar dividend from abroad is read as foreign, all of it.** A bank in Israel may show one figure with
  Israel's part inside: of 25 % that are 15 % abroad and 10 % here, a loss would give the 10 % back, and only the 15 % can be left.
- **The order of set-off is fixed** beyond the loss from abroad. The law lets the taxpayer choose it; here a loss goes
  against the same year's gains, then its dividends, the most taxed first, then on.
- **An asset's issuer** is the universe's guess in a plan: a shekel symbol is Israeli, a dollar one
  American unless the same company is known in Tel Aviv too. A security confirmed in the real portfolio
  (**Securities and their issuers**) counts as confirmed, and the plan's result names it.
- **The year's tax is paid on its last month end**, by a sale of every asset in its weight, with the sell
  commission. A tax larger than the account is left unpaid and taken off the end value.
- **A loss in a falling currency** ($G < 0$, $A < 0$, $|G| < |A|$) is in none of the circular's examples: the
  planner counts it as 0.
- **The tax shield** is a simplification for comparisons, not a rule of the law.
- **A deposit's row**, when the account is taxed every year, is its shares of the account, bought at the account's
  value on the day the deposit joins it: a tax sale or a rebalance mixes the lots, so a deposit's own value is not
  kept apart. The rows sum to the account.
