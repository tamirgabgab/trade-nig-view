# Phase RM — Real money: decisions on the real portfolio

- Status: **approved 2026-12-21, all 12 rounds** (`ROADMAP.md`). RM0 (ADR 0216), RM1 (ADR 0218), RM2 (ADR
  0222), RM3 (ADR 0225), RM4 (ADR 0228), RM5 (ADR 0232), RM6 (ADR 0236), RM7 (ADR 0234), RM8
  (ADR 0238), RM9 (ADR 0242), RM10 (ADR 0244) and RM11 (ADR 0247) are done; the demo is pending. The credit for tax withheld
  abroad after a set-off, left open by RM11, was decided and changed on 2026-12-24 (ADR 0250).
  Each round asks its questions first.
- Asked for by the user on 2026-12-21: more research on the proposals recommended the same day (the sale simulator, the
  portfolio's alerts, its stress tests, whether the decisions added value, the tax facts), a full list of additions,
  and a new phase in rounds with a model for each.
- Why this area: XY12 to XY16 show the real portfolio as it is. Almost nothing in the app answers "what happens if I
  sell", "is something wrong today" or "did my trades help".
- **Safety is unchanged** (`CLAUDE.md` §10): the ledger is typed or imported, no broker, no order, no credential. Every
  output is a list to read, an estimate and not tax advice. The ledger stays out of Claude's reach but for XY16's
  switch. A Telegram message of this phase never carries an amount, a holding or an account's name.

## What the research found
"Read" is a source or code read in full where cited; "excerpt" is a search engine's excerpt, to be read before code.

| # | Finding | Where from | State |
|---|---|---|---|
| F1 | A year's loss cannot be set against interest on savings plans and deposits, **nor against profits a mutual fund paid** (3.7). `capital_gains.settle` sets it against every dividend taxed at no more than 25%, and the ledger does not know which holding is a mutual fund. Whether an Israeli ETF (legally a mutual fund) falls under it is to be settled in RM0 | Income Tax Circular 10/2025, 3.7; `api/ledger_allocation.py`, `planner/capital_gains.py` | read |
| F2 | A loss on an asset abroad is set first against gains, dividends and interest from abroad, and only then against Israeli ones (3.8, 6.1). The Income tab says it does not model this; the simulator's saving can depend on it | same, 3.8 and 6.1 | read |
| F3 | The assessing officer may refuse a loss when the sale was meant to reduce tax improperly (5, citing the Segal ruling). Section 86: a transaction may be disregarded when improper tax reduction is one of its main purposes, even a lawful one; the test is an essential commercial purpose, without which it would not have been made. Segal lost on a private company's shares sold to his own company in late December, two weeks after a gain of about the same size; it says nothing of listed securities. No official text gives a number of days; the sources read have no Israeli 30-day rule. A Tel Aviv district ruling on a sale and repurchase of listed securities was reported in December 2026 (Bizportal, not read: the site refuses automated reads), so nothing on screen says what it held | circular, 5, and Supreme Court 7481/17, paragraphs 20 to 28 (read); a tax firm's articles (read); the district ruling (excerpt) | read / excerpt |
| F4 | When no tax was withheld (a foreign broker), the gain on traded securities is reported, **with an advance payment, by 31 July and by 31 January** for the six months before | Tax Authority, the 2025 annual-return guide, "capital gain" | read |
| F5 | A dollar security's loss that comes only from the dollar's fall is not a loss for an individual. A position can be down in shekels with nothing to harvest; `taxable_ils` already handles it | circular's annex; `capital_gains.RULES` | read |
| F6 | Of the tax facts, `capital_gains` (what a sale stands on) has all 10 verified (first in, first out since RM2, by regulation 5 of 2002, read at the National Insurance Institute's copy); RM3 added four, of which the losses an advance may count are known second-hand only. The unverified ones are the income tax (10 of 10), employee equity (15 of 15) and vehicles (5 of 16). This corrects the "37 marks, none verified" said in chat: `verified` is True by default | the code, counted by importing it | read |
| F7 | A nonresident's US estate tax starts at $60,000 of US assets, up to 40%; shares of US companies count wherever they are held, US-listed ETFs too. The IRS' list of estate-tax treaties has 17 countries and Israel is not among them. Irish funds are generally described as outside it | irs.gov (excerpt: the site is blocked from the session), advisers' pages | excerpt |
| F8 | The likeliest scenario that loses $L$ has a closed form under an elliptical law, and its distance says how plausible it is | Stockholm University 2019 report, arXiv 1906.11186 (excerpt); the algebra below checked | excerpt |
| F9 | "The same deposits in the index" has a standard form (KS-PME) and a yearly one (direct alpha), better than the difference of two IRRs | CFA Institute blog on Gredil, Griffiths and Stucke | excerpt |
| F10 | Households that traded most earned 11.4% a year against the market's 17.9% (1991 to 1996); a stock up was about 60% likelier to be sold than one down. Both are old US samples and are debated | Barber and Odean 2000; Odean 1998 | excerpt |
| F11 | Peers have what ChartLab lacks: Sharesight an unrealised capital-gains report for "what if I sell", a contribution report; Ghostfolio a rule check of the portfolio ("X-ray") | their help pages | excerpt |

Every tax statement is re-read at its source in the round that uses it, and marked `verified` or not on screen.

## The full list
Priority: **A** worth most for its size, **B** good, **C** only if wanted. "Research" gives the number in
[NEXT_PHASE_RESEARCH.md](NEXT_PHASE_RESEARCH.md) when it was proposed there; the others are new.

| # | Addition | Why | Priority | Round | Research |
|---|---|---|---|---|---|
| 1 | Tax ground: F1 and F2 in the set-off, each holding's kind (share, Israeli fund, foreign fund) and where its issuer is | the numbers of 2 to 6 stand on it | A | RM0 | — |
| 2 | Sale simulator: a holding and units, or a net amount wanted; the lots taken, the fee, the tax **on top of the year's other sales**, the net | the question asked before every sale | A | RM1 | — |
| 3 | The portfolio if sold today: the tax waiting in it, its value after tax, and the net worth after tax | today's value overstates what is yours | A | RM1 | — |
| 4 | Year-end list: the lots whose sale gives a deductible loss, what it saves this year, how much loss is still usable | time-bound: 31 December | A | RM2 | 18 |
| 5 | Each sale of the year in Form 1325's order, CSV and print | the annual return with a foreign broker | B | RM3 | — |
| 6 | The half-year advance: an estimate, and 31 January and 31 July in the Calendar and Today | F4; a date missed costs money | A (foreign broker), else C | RM3 | — |
| 7 | Portfolio rules that speak: XY15's five warnings and the drift from the targets in Today and the notification centre, Telegram if turned on | today they are seen only on the Risk tab | A | RM4 | — |
| 8 | US assets against $60,000 as a sixth rule | F7; cheap once 1 is there | A | RM4 | — |
| 9 | Ledger health: a stale price, no bars, an unconfirmed split, cash below 0, an old balance | a wrong ledger makes every number wrong | B | RM4 | — |
| 10 | Idle cash: its share, and what it would have earned at the Bank of Israel rate | small and constant | C | RM4 | — |
| 11 | Historical episodes on today's holdings, in shekels (`crises.py` has them for the Planner) | "what would 2008 do to me" | A | RM5 | 21 |
| 12 | Shocks: SPY −20%, the dollar ±10%, carried to every holding through the covariance; the apartment beside it | the same, for what has not happened yet | A | RM5 | 21 |
| 13 | Hedged against unhedged: the dollar's share of the variance, the least-variance hedge | a real choice between two funds | B | RM5 | 16 |
| 14 | Reverse stress: the likeliest scenario that loses a chosen amount, and how likely | turns a fear into a scenario | B | RM6 | 21 |
| 15 | The portfolio's VaR tested on its past: Kupiec, Christoffersen, Acerbi-Szekely | the Risk tab's number is checked by nothing | A | RM6 | 21 |
| 16 | The same deposits in the index: the shekels ahead or behind, KS-PME, direct alpha | the fairest benchmark for one's own money | A | RM7 | — |
| 17 | The frozen portfolio: what the holdings of the period's start would be worth untouched | the value of the trades alone | A | RM7 | 20 |
| 18 | Each holding's contribution in shekels, adding up to the profit | where the money came from | A | RM7 | 20 |
| 19 | How much evidence: the interval, and the years needed to tell the gap from luck | keeps 16 and 17 honest | A | RM7 | 23 |
| 20 | After each sale: the symbol against what replaced it, 1, 3, 6 and 12 months on | one's own selling, trade by trade | B | RM8 | — |
| 21 | The disposition measure: gains realised against losses realised | F10, on one's own trades | C | RM8 | — |
| 22 | What it all costs: commissions, fund fees, tax withheld, a year, in shekels and as a share | never added up today | B | RM8 | — |
| 23 | A thesis per holding: why, what would make me sell, a review date that comes up in Today | written before, read after | A | RM9 | — |
| 24 | Personal rules checked on real transactions, kept against broken | the cost of a broken rule | B | RM9 | 28 |
| 25 | A real transaction linked to its journal decision | paper and real records meet | C | RM9 | — |
| 26 | The whole exposure: the portfolio and the employer's shares (vested and not) together | concentration no tab shows | A (with RSU or ESPP), else C | RM10 | — |
| 27 | Dated goals on the real portfolio: the probability, and the deposit that reaches it | the Planner has P(goal), not tied to the ledger | B | RM10 | 17 |

**Not recommended:** Brinson-Fachler attribution (noise with 5 to 15 holdings; 17 and 18 answer the same question),
looking through an ETF to its shares (needs a holdings source the app has not), suggested replacements for a harvested
holding (close to advice, and near F3), a portfolio optimiser on the real money, any broker connection (§10).

## Rounds
The model is the one recommended for the round's session, as in [LK_PLAN.md](LK_PLAN.md): **Opus** where a definition,
a law's reading or money arithmetic is designed, **Sonnet** where the engine exists and the round presents it. The
effort is the reasoning effort: **xhigh** where a wrong number would look right.

| Round | What (additions) | Main risk | Model | Effort | Size | Needs |
|---|---|---|---|---|---|---|
| RM0 | **Tax ground** (1): F1, F2, first-in-first-out's source; a holding's kind and issuer, proposed from the universe and editable; the Income tab on the corrected rule | It can move existing Income-tab numbers; a law read wrongly. The user approves the change first | Opus | xhigh | M | — |
| RM1 | **Sale simulator and the value if sold today** (2, 3) | The tax is the year with the sale less the year without it, not 25% of the gain; it writes nothing | Opus | high | M | RM0 |
| RM2 | **The year-end list** (4) | F3 and F5 said plainly; a list, never "sell" | Opus | high | M | RM1 |
| RM3 | **Papers and dates** (5, 6) | The form's columns by the year's form; the deadline only for accounts with no withholding | Sonnet | high | M | RM0 |
| RM4 | **The portfolio's guard** (7, 8, 9, 10) | Noise: one message on crossing, none until it is back inside a band; no private detail in Telegram | Opus | high | L | RM0 for 8 |
| RM5 | **Stress: episodes and shocks** (11, 12, 13) | A holding younger than the episode needs a stand-in, named on screen; correlations of calm days understate a crash | Opus | xhigh | L | — |
| RM6 | **Reverse stress and a tested VaR** (14, 15) | Two different tests: today's weights on the past, and the portfolio as it was | Opus | xhigh | M | RM5 |
| RM7 | **Did my decisions add value** (16, 17, 18, 19) | Deposits, withdrawals, splits and currency must add up to XY13's profit to the shekel | Opus | xhigh | L | — |
| RM8 | **After the sale, and the costs** (20, 21, 22) | Few trades: intervals, and "not enough yet" | Opus | high | M | RM7 |
| RM9 | **Thesis, rules, the journal** (23, 24, 25) | A new `app.db` schema version with its migration and fixture (AB3) | Opus | high | L | — |
| RM10 | **The whole exposure and the goals** (26, 27) | The Planner's equity plan is an input form, not a record: which grants count is the user's choice | Opus | high | M | RM5 |
| RM11 | **The close**: learn pages, the guide, the phase review (code-review high), the walkthrough, one demo | — | Sonnet | medium | M | all |

**Order:** RM0, RM1, RM2 (the year-end list is worth most before 31 December), RM3 (before 31 January), RM4, RM7, RM5,
RM6, RM8, RM9, RM10, RM11. RM4, RM5, RM7 and RM9 can run in parallel sessions. RM2 with RM3 may share one session.

**If only a part is wanted:** RM0 to RM2 is the smallest set that stands alone; RM0 to RM4 and RM7 is the
recommended core.

**Beside Phase LK:** RM works in `app/ledger` and the Portfolio page, LK in the expression language and the Watch
board. They meet in one place: RM4's "speak once, re-arm inside a band" is LK7's hysteresis, so RM4 after LK7 reuses it.

## Answers (2026-12-21, before RM0)
1. **Past years** in Income & tax: corrected, without the old numbers.
2. **The Planner** is corrected too; its numbers may move.
3. **A security nobody classified**: the app's suggestion counts, marked **Not checked**.
4. **The securities' table** is in the Income & tax tab, sold ones included, with one button that confirms all.
5. **What an Israeli fund or ETF paid out** takes no loss; the screen says a bank may count otherwise.
6. **Held:** US shares and ETFs with dividends, and an Israeli company that trades in the US. No foreign fund in Tel
   Aviv, no paying Israeli ETF.
7. **A foreign broker that withholds no Israeli tax: yes**, so RM3 stays before 31 January.
8. **The ROADMAP** takes all 12 rounds.
9. **Settings › Tax**, a new section, as Phase DEF did: the rates and the capital gain's base move there with their
   saved values.
10. **Its form:** a mode (Strict, By the law, Lenient) and a switch per rule; any other mix shows Custom.
11. **Strict has both meanings, with a switch between them:** at first a loss counts only against the same year's gains;
    the other is no set-off at all. Lenient is the estimate before RM0.
12. **The Planner takes the rules from Settings**, and its result says which were used.

## Answers (2026-12-22, before RM1)
0. **The Planner reads each security's confirmed kind and country: yes** (RM0's open question), if it can be done.
1. **Where it opens:** a button in each Holdings row, and the chart's right-click menu while the symbol is held.
2. **The surtax: yes**, from a yearly income in Settings › Tax; empty is not counted. It enters the simulator, the value
   if sold and Income & tax.
3. **Comparisons: both.** Today against January, and with an amount wanted a list of what each holding would take.
4. **The price:** the last close with its day, editable.
5. **The value if sold:** Net worth, and columns in Holdings with a note that the rows do not add up.
6. **The apartment** in Net worth: its betterment tax and selling costs too.
7. **The rebalancing plan** takes the same calculation; its numbers may move.
8. **Claude: a read-only tool**, behind the existing switch.

## Answers (2026-12-22, before RM2)
0. **A loss whose symbol is bought again near the sale, three modes: yes.** Lenient counts it; By the law (the default)
   counts it, marks it **Loss at risk** and says the tax without it; Strict does not count it.
1. **The days: 7 before and after the sale**, a field in Settings › Tax. The same symbol, in all the user's accounts.
2. **A line is the whole holding.** Part of one is tried in the simulator.
3. **The lots go first in, first out, with a note** when a newer lot holds a loss: what it would save if the user proves
   to the assessing officer that it is the one sold (regulation 5).
4. **The threshold:** the saving is above the sale's fee and above ₪100, a field in Settings › Tax. The holdings that are
   down and save nothing are listed apart, each with its reason.
5. **Several together:** a check box a line, all checked at first, and the joint saving, the loss used this year and the
   loss carried on. A check box keeps nothing and sells nothing.
6. **Where:** Income & tax the whole year; one line in Today in December, only when something would save.
7. **The end of the year:** the trade's day decides, as now; the screen says the last day that is safe by the settlement
   too (30 December in 2026), and marks a later sale.
8. **Claude: a read-only tool**, behind the existing switch.

## Answers (2026-12-22, before RM3)
1. **The reporting track:** a yearly return, and advances.
2. **The losses the advance counts:** a field in Settings › Tax with three modes. By the guidance (the default): the losses
   not used yet, of accounts with no withholding and of earlier years; a loss at the Israeli bank is not counted, and the
   screen says how much it would take off with the assessing officer's approval. Lenient: also the bank's. Strict: only
   the same half-year's, of accounts with no withholding.
3. **The CPI:** aligned everywhere to the form's rule, the last index published before the day; the past years' tax
   printed before and after.
4. **Form 1325's table:** only accounts with no withholding.
5. **The reminder:** Today, 30 days before (a field), a warning in the last 7; only when such an account sold, no amount.
6. **A mark "reported"**, with an optional paid amount shown against the year's estimated tax.
7. **No Telegram:** the Calendar and Today only.
8. **Form 1324** (dividends from abroad): not in this round; on the list of proposals.

## Answers (2026-12-22, before RM4)
1. **Which rules speak at first:** only the ones that matter: one holding too large, the US assets and the ledger's
   health. The others (currency, sector, share of the VaR, the five largest, the drift from the targets) have a switch,
   off at first, and stay on screen. Idle cash is on screen only.
2. **The band to speak again:** one percentage point, a field.
3. **When:** once a day, after New York's close.
4. **Telegram:** off, with a switch; its message has no amount, no security and no account.
5. **US assets:** one message, only at 100% of the $60,000.
6. **Dollar cash at a US broker:** a line of its own, not in the sum.
7. **The drift from the targets:** 5 percentage points.
8. **Today:** a line only when the rule is crossed.

## Answers (2026-12-22, before RM5)
1. **Episodes:** the seven of `crises.py` that a portfolio of securities has prices for (2000 on), and a period of the
   user's own by two dates. 1973-74 and 1983-85 are listed with the reason they are not computed; the dwelling prices'
   fall is not a portfolio's.
2. **A holding younger than the episode:** what it follows. A fund takes the index it tracks, a US share its sector's
   ETF, an Israeli share the TA-125 at its beta, and anything else SPY at its beta.
3. **The stand-in is a suggestion the user can change** for each holding, and it is saved (`app.db` version 14).
4. **Where:** a new tab, Stress.
5. **A shock of one factor moves the other with it**, with a switch that holds the other still.
6. **Factors:** SPY and the dollar, in percent, alone or together.
7. **Bad months:** a second row, by the market's worst fifth of months.
8. **The apartment:** fixed at today's value, with a field for its own change; the mortgage does not change.

Decided without a question: the relations are read on overlapping months (21 weekdays), not on days. Tel Aviv closes
before New York opens, so on daily returns a Tel Aviv fund of the S&P 500 has a beta of 0.17 to SPY in shekels, and
on months 0.91 (measured 2020 to 2026). No Claude tool reads the new tab.

## Answers (2026-12-22, before RM7)
1. **The index:** SPY, with a field for any other symbol; each deposit buys it on its day at that day's dollar.
2. **The dividend tax:** the index pays 25% of its dividends too, with a switch to gross. Measured on SPY: 277% in ten
   years gross, 263% after the tax.
3. **Money put in after the frozen portfolio's start** buys the frozen mix, and a withdrawal sells it.
4. **The frozen portfolio's start:** the period chosen (the year's start, a year ago, a date typed), and a table by
   calendar year, each frozen on its 1 January.
5. **Where:** a new tab, Decisions.
6. **After tax:** one more row, if everything were sold today: RM1's tax on the user's side, the same rules on the
   index's purchases. Only since the start.
7. **Evidence:** the yearly gap with its 95% interval, whether it can be told from luck and the years it would take;
   under 12 full months only the shekels, and "not enough yet".
8. **Funds** (study, provident, pension): in, so that the contributions add up to Performance's profit, with a switch.

Decided without a question (the design, reviewed before any code):
- **Contributions** come first and stand on one valuation: the loop that values an account (`performance.securities`) also
  gives each holding's days. A holding made its change of value less the money put into it, at each day's rate, split into
  the price, the dollar (by the trade's currency, as Performance), the dividends after tax and the commissions; then each
  fund, the cash with the conversions, and the accounts' fees and taxes. They add up to `Period.profit` exactly.
- **The same money in the index:** each account's flows $f_t$ (Performance's own) buy it at the day's close,
  $M_e = V_{s-1} I_e / I_{s-1} + \sum f_t I_e / I_t$; ahead is $V_e - M_e$, with KS-PME (what is held for each shekel there)
  and direct alpha (`xirr` of the carried flows, for more than a year). The index's dividends go back in after Settings ›
  Planner's dividend tax, $r = r_{close} + (1 - \tau)(r_{adj} - r_{close})$, for the money of the taxed accounts; the exempt
  ones' and the funds' grows gross. No commissions. The day withdrawals emptied it is said.
- **The frozen portfolio** pools the accounts of securities (a transfer between two nets to 0, an account opened later has
  a mix to buy) and leaves the funds out: they are the same on both sides. It is played by the same valuation as a ledger of
  its own: the lots and the cash of the day before, the ledger's later splits and account fees, and its dividends: the
  ledger's own, in proportion to the units frozen, and the bars' (after tax) only while the ledger no longer holds the
  security. The `tax` rows are left out: they are the tax of sales it never made. A period with no trade and no flow has a
  gap of exactly 0. Nothing held at the start: not computed, and said (so never since the start).
- **Evidence** is on the gap of the time-weighted returns, which may differ in sign from the shekels ahead (they count the
  timing), and is labelled so. Full calendar months with money in them (Tel Aviv and New York do not close together,
  RM5): $a = 12\,\bar d$, $\tau = \sqrt{12}\,s_d$, the interval $a \pm t_{n-1}\,\tau/\sqrt{n/12}$, the years $(2\tau/a)^2$. Against the
  index over the period; against the frozen portfolio over the months of every year of the table.
- **After tax**, only for all the accounts since the start: each side sold today with no commission, less the tax of every
  sale up to it. On the user's side the `tax` rows are added back and every year's estimated tax is taken off, so a tax
  not paid yet counts. The index's purchases, reinvested dividends and withdrawals are played by `book.run` and taxed by
  `ledger.tax` with the same rates, loss rules, carried loss and yearly income; its lots' value must equal the formula's.
  Buying back near a loss is only the user's.
- No schema change of `app.db`. No Claude tool reads the tab.

Found while planning, and fixed first: a split after everything was sold could not be entered, so Performance valued the
days the security was held in the split's terms (a tenth of its value for a 10:1 split). It is entered now, and
**Check splits** and the ledger's health ask for it.

## Answers (2026-12-22, before RM6)
1. **Which VaR:** a day, a week and a month. The day's number stays as it is; the week's and the month's are read from real
   overlapping weeks and months, and not from the day's by the square root of time. Measured on half VOO and half a Tel Aviv
   S&P 500 fund, at 5%: the day times √21 says 7.66% a month, and the months
   themselves 4.87%. A month can hardly be tested on a few years: said so.
2. **The loss to reverse from:** percent or shekels, one field with a switch, 20% at first; the other is shown beside it.
3. **Over how long:** a month, three months or a year; a year at first.
4. **The scenario:** the likeliest (SPY, the dollar and every holding), and beside it SPY alone and the dollar alone.
5. **How likely:** the formula's probability, and how often it happened to today's portfolio since 2000; the screen says when
   the two are far apart.
6. **The past today's holdings are tested on:** a switch between since 2000 with the stand-ins, and the last 1,000 trading
   days of real prices.
7. **A VaR that fails its test** is said beside the number (how often broken, how often expected; too low, too high, too few
   to tell). The number does not change.
8. **No message** from the guard on a day beyond the VaR: on screen only.

Decided without a question (the design, reviewed before any code):
- **The paths are RM5's** (one a holding, stand-ins before its first bar). A period of $h$ weekdays (5, 21) is the product of
  the daily factors, today's shekels held through it.
- **The week's and month's VaR and ES**, by the two methods of the day's. Normal: the mean and the deviation of the
  portfolio's own overlapping periods. Filtered historical: the days rescaled to today's volatility, then compounded to
  periods. The week reads the last 2 years and the month the last 8 (at least 2), about 100 periods that do not overlap in
  each. Measured since 2000 on SPY and on half SPY half TA-125 in shekels, at 5%: the week broken 4.8% to 6.1%, the month
  4.9% to 7.7%; a month read from 2 years is broken 7% to 10% of the time.
- **A test is a walk of the number shown:** each forecast is made as the number on screen is, from what was known at its
  close; the loss is what those shekels made in the next period, and periods do not overlap. The day's is on the days every
  holding traded; with real prices only its last forecast must equal the number shown (a test asserts it).
- **Since 2000 or the last 1,000 days** is a choice of outcomes: the second counts only periods in which each holding moved
  by its own prices. The week's and month's windows reach back over the stand-ins in both, as their numbers on screen do: a
  month read from the 2 or 3 years of real prices left would test another estimate. A holding joins once its prices allow it,
  and the weights are its share of what is measured then.
- **The portfolio as it was** is the same walk with each close's shekels from XY13's daily values. A fund enters with today's
  basket, as in Performance; what has no prices is left out, and the share measured is shown. A day's own trades are not in it.
- **Three tests:** Kupiec (how many), Christoffersen (whether they come together), Acerbi-Szekely's $Z_2$ (how deep, its p by
  500 seeded simulations of the forecast). A verdict needs 5 expected breaks, else "too few to tell"; beside the number it
  is the counts, broken against expected. A right VaR fails one test in twenty by luck, and the screen says so.
- **Reverse stress** reads the moments of the overlapping months of 20 years, in shekels, with SPY and the dollar as two more
  columns of weight 0, times the length. A holding that would lose more than all of it is held at −100% and the rest is solved
  again (one that need not be held is let go), so the scenario always loses exactly what was typed. **SPY alone** and **the dollar alone** are solved on RM5's own
  shock with the other factor staying where it is, its months' means times the length: typed into the shock above with its
  switch off, a month's answer loses the same amount. (With the other factor following, the dollar alone has no answer for a
  portfolio of US shares: the shares tended to rise as it fell. Measured, and changed while building.) No move from −99% to +100% does it: said so. The likeliest scenario's SPY and dollar explain only a part
  of its loss (the holdings' own falls are the rest): said so.
- **The history beside it** is every start since the first day the paths measure (named on screen): the share of the starts, how many separate times, and the
  worst. Measured for a loss of 20% in a year on SPY in shekels: the formula 1.9%, the history 5.0% of the starts, 4 times.
- The page only: `app/tools/catalog.py`'s `portfolio_risk` tool reads `GET /ledger/risk`, so the new numbers have a route of
  their own. No schema change of `app.db`, no new dependency.

## Answers (2026-12-22, before RM8)
1. **What a sale is judged against:** both what was bought with its money and the index (SPY, or the one picked in Decisions), side
   by side. The first says whether the switch paid; the second, whether leaving did.
2. **A buy with the sale's money:** the same account's buys from the sale's day to 30 days after it, in order, until the money is
   used; the rest counts as cash.
3. **Tax and commission:** the comparison is before them, and what the sale cost stands beside it.
4. **The disposition measure:** every sale, and again without December (as Odean does), since year-end losses are sold for the tax.
5. **Funds' fees:** a list with each one's source and date, which the user confirms, corrects or types once a fund. No number: "not
   known", never 0. A new field of `app.db`.
6. **Tax in the costs:** in rows of its own under the total; the total and its share are commissions, conversions and fees.
7. **Where:** the sales in Decisions, the costs in Income & tax.
8. **How few:** the sales are always listed; a mean with its interval from 10 sales, else "not enough yet".

What follows from them, decided while planning:
- **The day's closes**, not the trade's own prices: the bars are adjusted for every split, and one after the last unit was sold is
  not in the ledger. What the price did between the trade and that day's close is left out: said so.
- **Money waiting is cash** in the sale's currency until each buy's day, and each buy is followed from its own day.
- **A sale bought back** (most of its money went into the same symbol, as after a year-end harvest) is listed and left out of the
  means: it was no decision to leave, and its gap of 0 would narrow the interval.
- **Sales whose months overlap are not separate evidence.** Simulated (a common factor of 10% a year, 30% of its own): the plain
  t interval held the truth in 82% to 96% of the runs, the one below in 94% to 100%.
- **The disposition measure has an exact test**: how many of the sales would be at a gain had they been picked at random from what
  was held on each day. It says by itself when there are too few.

## Answers (2026-12-23, before RM9)
1. **A thesis is offered, not asked for:** a buy typed for a symbol with none offers it and can go without; Holdings says which
   symbols have one. A file's buys ask nothing.
2. **A broken rule is marked, and its reason asked** in the form (one line, kept beside it); it never stops a row. A file's rows are
   marked, and their reason can be written later.
3. **The rules:** eight, each with a switch and a number: a symbol's share after a buy (20%), buys a month (3), days held before a
   sale (90), days before a buy back (30), no buy with no thesis, the commission's share (0.5%), no buy after a rise of 20% in a
   month, no sale after the index fell 10% in a month.
4. **The trades before a rule** are shown, apart from those since it.
5. **What breaking a rule cost:** each trade against the index 1, 3, 6 and 12 months on, the kept against the broken, from 10 on
   each side.
6. **The review:** a year on, in Today; no Telegram.
7. **At a sale** the thesis is shown, in the simulator too, and the form asks whether this is the reason written; the answers are
   counted in Decisions.
8. **The link to the Trade plan's journal** (25): not in this round; on the list of proposals.

Decided without a question (the design, reviewed before any code):
- **A thesis is a symbol's**, over all the accounts, kept in versions: an edit, or **Still holds**, writes a new one, and the ones
  before it stay with their days. It can be written before anything is bought. A first version later than the first buy says so.
- **A trade** is what an account bought, or sold, of a symbol on a day, as RM8's sale: an order filled in three rows is one buy.
- **A rule has a history too**: switched on, changed or off on a day. A trade is judged by the rule as it was on the trade's day;
  one from before it (or from days it was off) by today's number, and counted apart. A changed number does not rewrite the past.
- **All are off at first**: a rule nobody chose is not a personal one.
- **Their numbers** are read at the trade's day: the share at that day's close, over the whole portfolio, as the Risk tab's rule;
  days held from the newest lot the sale took (first in, first out); the month's rise and fall to the close before the trade. The
  index of the last rule is SPY always, whatever index the tab compares with.
- **The sign** is the trade's: a buy's is the symbol less the index, a sale's the index less the symbol, so a plus is a trade that
  paid. Broken less kept has the interval, over both groups together, with overlapping months counted as less (RM8's kernel).
  A trade in the index itself has none.
- **The commission rule costs what was paid above the limit**, in shekels: what a commission did to the later price is nothing.
- **The answers are kept by the trade** (account, day, symbol, side), beside the transactions and not in them: they stay when a file
  is imported again, and `GET /ledger/transactions`, which Claude reads with XY16's switch on, does not have them. No Claude tool
  reads a thesis, a rule or a reason.
- **Where:** theses in Holdings, the rules in Decisions; the review's length in Settings › Portfolio. `app.db` version 17.

## Answers (2026-12-23, before RM10)
1. **The employer's shares** are with the trustee and in no account of the ledger: counted beside it, with nothing twice.
2. **Where they come from:** a record of its own in the Portfolio page, kept in `app.db`: the share, the grant's day, the units, the
   vesting and what was sold. One button fills it from the Planner's Equity tab, and each grant can be corrected.
3. **Not vested yet:** two numbers side by side, with what vested and with everything. A value and the net worth count only what vested.
4. **Where they count:** a new exposure table (Allocation), Net worth before and after tax, and Stress behind a switch. The $60,000
   rule stays without them, and its screen goes on saying so.
5. **The return ahead of a goal:** two odds side by side, the portfolio's own history, and the same swings with a lower mean, set in
   Settings › Portfolio.
6. **Several goals:** each with the accounts picked for it; an account that serves two is warned of.
7. **Reached** is after tax and in today's shekels; a goal can be a fixed sum instead.
8. **The employer's shares in a goal:** by goal, off at first, and only what vested.

Decided without a question (the design, reviewed before any code):
- **An award** is one RSU grant or one ESPP purchase: units and price as they count today, after any split. An RSU's tranches and its
  102 reference (the 30 days before the grant) are `equity_lots.rsu_lots`' own; an ESPP purchase's reference is its day's close. What
  was sold comes off the oldest tranches.
- **Its tax if sold today** is section 102's, by `equity_lots.split`, on top of Settings › Tax's yearly income and of the
  portfolio's own gains if all of it were sold with them; with no income typed the work part is taxed at the top rate, and says so.
- **The exposure table** has three columns, the portfolio, with what vested, and with everything: the employer, its sector, its currency, the
  largest holding and the five largest.
- **The net worth's chart** stays without the employer's shares: the days they were sold are not recorded.
- **A goal's worlds** are drawn in blocks of months from the holdings' joint past (RM5's paths, stand-ins too), with the dollar and the
  CPI of the same months. Each account keeps today's mix, restored every month, less its fund's fees; a fund with no basket stays at its value.
  The deposits are split by what the accounts are worth today, and rise with prices when the goal does.
- **The cautious odds** move every month by the same amount, so that the yearly return above prices is Settings' (3% at first), and never above the
  history's. The employer's share has the index's mean in both, as in ES5.
- **The tax on the day** is each account's: none in an exempt one, else Settings › Tax's rate on the gain over the cost, indexed by the
  mix's own share of the dollar and the CPI (`capital_gains.taxable`), losses set against gains, and the surtax when an income is
  typed. Restoring the mix on the way is not taxed, and dividends are counted before their tax.
- **The deposit a goal needs** is not searched over noisy odds: what is left on the day only rises with the deposit, so each world has
  the least deposit that reaches the goal (by halving), and the one for 80% (Settings) is their 80th percentile.
- **How much history** stands behind it is said beside the odds: 26 years hold about 2.6 separate decades.
- **Where:** the awards in Holdings, the exposure in Allocation, the goals in a tab of their own. `app.db` version 18.
  No Claude tool reads an award or a goal.

## Answers (2026-12-23, before RM11)
Asked in Hebrew, eight questions in two rounds. The round now holds three additions beside the close.

1. **The phase's review:** one `code-review` at high per track, A the tax (RM0 to RM3), B risk and stress (RM4 to RM6), C decisions,
   costs and rules (RM7 to RM9), D the employer and the goals (RM10), and one of the seams between them.
2. **The learn pages:** one new page, for the goals and the employer's shares, its worked example tested in pytest.
   `portfolio-risk-tax` stays whole.
3. **The combined demo:** about 12 steps that replace the rounds' 37, by urgency: what has a date first (the year-end list before
   31 December, the half-year's report before 31 January), then in the order of the screens. The rounds' steps move to
   `docs/history/demo-archive.md`.
4. **Added to the round:** the account deleted in the middle of a request (open since RM1), a fan chart for a goal, and Form 1324.
   Not picked: a line for the goals in Today.
5. **Form 1324's accounts:** only those with no Israeli tax withheld, as Form 1325's papers (RM3).
6. **Interest:** a new kind of ledger transaction, gross and tax withheld, typed or from a CSV; it enters the cash and the
   year's tax. No number moves until interest is typed. No new `app.db` version is needed: the kind is a free text column (the
   question said one was, before the schema was read).
7. **A finding that moves a number already seen** (a tax, a goal's odds, a VaR): fixed without stopping, and told in the round's summary
   with the number before and after.
8. **One round, after FL1** is on `main` with a green CI: one push to `main`, one CI run. On 2026-12-23, with FL1's code on
   `main` and its CI red on one test of the chart's tape, the user asked to start at once.
9. **Interest's rates** are two fields in Settings › Tax: 25% in dollars and 15% in shekels at first.
10. **No securities loss is set against interest on cash.**
11. **The country of the interest** is filled in by hand on the form: no new column in `app.db`.
12. **The fan opens with a button** in each goal, by history or cautious, and is computed only then.

The form's lines are the module `app/ledger/form1324.py`. Building it found that **a dividend from abroad in an account with no Israeli
tax withheld was never charged Israel's part**, and that a loss set against it brought back a tax that was never paid. Both
are corrected (answer 7): the year's tax now has that part as `owed`.

Read on 2026-12-23, before any code, in Form 1324 for 2025 and the 2025 annual-return guide (both in the sources):
- **The lines the ledger can fill**, each with the country, the income in shekels and the tax paid abroad (the income's field, then the
  tax's): dividends at 25% (462, 431), interest at 25% (457, 417), interest at 15% (460, 412), and listed securities (439, 422), where
  the form asks for the **total of the sales** as Form 1322 has it, not for the gain.
- **Income is after set-offs** (the form's note 2). The tax paid needs a certificate (note 4) and may hold an unused credit of 2020 to 2024
  (note 5), which the ledger does not know: said on screen, never guessed. The page fills the form's lines and computes no credit
  of its own; its amounts tie to the year in Income & tax.
- **Interest on a deposit** pays 15% when it is not linked, and 25% when it is; a deposit in a foreign currency is measured against that
  currency's rate, and so counts as linked. Dollar interest is 25%, shekel interest 15% (the guide, fields 21 to 23).
- **A loss on securities** may be set against interest from securities taxed at no more than 25% (the guide, field 15). Interest on
  cash is not that: it never enters the losses' set-off (`capital_gains.settle`).
- **The country** is where the income was made. For a capital-market certificate that names none, the guide takes the country the security trades in
  (Nasdaq: the United States), and allows "not known". Whether income is from abroad at all stays RM0's question, the issuer's.
  An Israeli company's dividend in New York is therefore not on this form.
- **Not found:** the text of the conversion rules the form's note 1 names. The ledger's own rule stays (the Bank of Israel's rate of the
  day), marked as not checked against that text, on screen too.

Decided without a question (the user may change them):
- **The order:** the three additions, then the review over all of the phase with them in it, then the learn page, the guide, the
  screenshots and the demo. Work on the way is saved on the session's branch, not on `main`.
- **Numbers held for the round:** ADR 0247 and demo steps 1971 to 1990 (LK16 holds ADR 0246 and 1955 to 1970).
- **The fan** shows what is left on the way, after tax and in today's shekels as the goal's sum is, for the odds picked (history or
  cautious), beside the goal's line. It draws the worlds the odds are counted from, so its share above the goal on the day is the odds.
- **The paragraphs on the Portfolio page** are shortened as FL1 did on the other pages (it left these to RM11): every warning and
  every number stays.
- **No Claude tool** reads the interest's lines of the form, a goal or an award, beyond what XY16's switch already opens.

## The arithmetic each round pins to a golden model
- **The sale's tax (RM1, RM2):** with $Y$ the year's settled tax (`tax.years`), $\text{tax}(s) = Y(\text{year} + s) -
  Y(\text{year})$, dividends' refund and the carried loss included. A harvest's saving is $-\text{tax}(s)$; the loss
  not used this year is shown apart, since it is worth nothing until a later gain.
- **A shock carried to every holding (RM5):** with the shocked factors $F$ at $s$,
  $E[r \mid r_F = s] = \mu + \Sigma_{\cdot F}\Sigma_{FF}^{-1}(s - \mu_F)$.
- **Reverse stress (RM6):** the scenario of least distance that loses $L$ is
  $x^* = \mu - \frac{w^\top\mu + L}{w^\top\Sigma w}\Sigma w$, at the distance $(w^\top\mu + L)/\sigma_p$. Check:
  $w^\top x^* = -L$.
- **The same deposits in the index (RM7):** each flow $f_t$ carried by the index to the end,
  $\sum f_t I_T/I_t$, against the value; KS-PME is their ratio form and direct alpha the yearly rate of the carried flows.
- **The evidence (RM7):** the years a yearly gap $a$ needs at a tracking error $\tau$ and $t = 2$ are
  $(2\tau/a)^2$: a 3% gap at 10% needs about 44 years. The screen says so beside the number.

- **After a sale (RM8):** $w_j$ of the money went into the symbol $j$ on the day $b_j$, with $G$ a close with its dividends in the
  view's currency and $C$ the sale's currency in it: $\text{into}_h = \sum_j w_j \frac{C_{b_j}}{C_s}\frac{G_{j,s+h}}{G_{j,b_j}} +
  (1 - \sum_j w_j)\frac{C_{s+h}}{C_s} - 1$.

## Questions to ask before each round
- **RM0:** may the Income tab's past years change when the rule is corrected (old and new shown once)? Is any account
  at a foreign broker, with no Israeli tax withheld?
- **RM1:** where it opens (the holding's row, the chart, both); does the surtax enter (it needs a yearly income typed)?
- **RM2:** whole positions or single lots (first in, first out fixes which are sold first)? From which saving a line shows? Answered
  above.
- **RM3:** the form's fields only, or the advance's estimate too? A reminder how many days before? Answered above.
- **RM4:** which rules speak at first; the band to re-arm; Telegram on or off at first; once a day or on every price?
  Answered above.
- **RM5:** which episodes; which stand-in for a young holding (its sector's ETF, or the index at its beta)? Answered above.
- **RM6:** the loss to reverse from (an amount or a share); how long a past for the test? Found in RM5: the Risk tab's VaR
  reads daily returns, and on those a Tel Aviv fund of the S&P 500 has a beta of 0.17 to SPY, against 0.91 on months. Should
  the VaR take New York's day before for Tel Aviv, or months? Answered above.
- **RM7:** the index (the S&P 500 in dollars, in shekels, or a mix); from when the frozen portfolio starts? Answered above.
- **RM8:** against what a sale is judged (the index, or what was bought with its money)? Answered above.
- **RM9:** is a thesis asked at every buy, or offered? Does a broken rule only mark, or ask first? Answered above.
- **RM10:** do unvested shares count, and at what share? Which goals? Answered above.

## Sources
- Supreme Court, [7481/17 Kfar Saba Assessing Officer v. Segal](https://www.capitax.co.il/Attachments/7481-17.pdf)
  (26 August 2019); a tax firm on [selling and buying back listed securities](https://www.capitax.co.il/content/2/527)
- Israel Tax Authority, [Income Tax Circular 10/2025](https://www.gov.il/BlobFolder/policy/professional-directives-271125-1/he/IncomeTax_professional-directives-271125-1.pdf),
  the [2025 annual-return guide](https://www.gov.il/BlobFolder/generalpage/income-tax-guide-knowyourright/he/Guides_IncomeTax_da-2025.pdf)
  [Form 1324 for 2025](https://www.gov.il/BlobFolder/service/reporting-and-payment-2025-annual-tax-report-for-individuals/he/Service_Pages_Income_tax_annual-report-2026_1324-2025.pdf)
  and [Form 1325 for 2025](https://www.gov.il/BlobFolder/service/reporting-and-payment-2025-annual-tax-report-for-individuals/he/Service_Pages_Income_tax_annual-report-2026_1325-2025-ACC.pdf)
- IRS (excerpts): [estate and gift tax treaties](https://www.irs.gov/businesses/small-businesses-self-employed/estate-gift-tax-treaties-international),
  [Form 706-NA's instructions](https://www.irs.gov/instructions/i706na),
  [the study of nonresidents' estates](https://www.irs.gov/statistics/soi-tax-stats-nonresident-alien-estate-tax-study-metadata)
- Barber and Odean, [Trading Is Hazardous to Your Wealth](https://faculty.haas.berkeley.edu/odean/Papers%20current%20versions/Individual_Investor_Performance_Final.pdf);
  the [disposition effect](https://en.wikipedia.org/wiki/Disposition_effect)
- [PME against direct alpha](https://blogs.cfainstitute.org/investor/2014/07/23/evaluating-private-equity-performance-pme-vs-direct-alpha/);
  reverse stress: [arXiv 1906.11186](https://arxiv.org/pdf/1906.11186),
  [a 2019 report](https://kurser.math.su.se/pluginfile.php/19448/mod_folder/content/0/2019/2019_4_report.pdf?forcedownload=1)
- Peers: [Sharesight's unrealised capital-gains report](https://help.sharesight.com/au/unrealised_cgt_report/),
  [Ghostfolio](https://github.com/ghostfolio/ghostfolio)

## Proposals for a later round
- **An earlier year's foreign tax credited in a later one** (ADR 0250 shows it by year and credits nothing): linked to the CPI, the
  oldest first, for five years, and only what the user marks as claimed in the annual return.
- **A line for the goals in Today** when the odds of one fall below the share it should have (offered in RM11, not picked).
- **A real transaction linked to its journal decision** (25, put off by the user before RM9, 2026-12-23): the planned entry, units and
  day beside the real ones, for the trades planned in the Trade plan; kept on the ledger's side, since the chat's `journal` tool
  reads the journal without XY16's switch.
