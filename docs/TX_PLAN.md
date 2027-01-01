# Phase TX — The tax page of the whole year (plan)

- Status: **TX1 and TX2 done, together** (2027-01-01, [ADR 0310](adr/0310-one-tax-year-on-a-page.md); their answers are [below](#the-answers-for-tx1-and-tx2)). **TX3 done** (2027-01-01, [ADR 0311](adr/0311-now-or-wait.md); [its answers](#the-answers-for-tx3)). **TX4 done** (2027-01-01: the review is [TX_REVIEW.md](TX_REVIEW.md), what it corrected is [ADR 0312](adr/0312-what-a-loss-carried-on-saves.md), and the learn page is `docs/indicators/one-tax-year.md`; [its answers](#the-answers-for-tx4)). The user approved the phase on 2027-01-01.
- Asked for by the user on 2026-12-30: not only a list at the year's end, but at any moment what a loss would take off this year's tax, what it costs to put a sale off, what
  is lost on 31 December, and the last safe day of each kind of security; each with its whole sum, and with "what if I do nothing". The user will build it in spare time, so this plan stands alone.
- **An estimate, not tax advice.** The page says so at its top, as Income & tax does. It recommends no sale, names no replacement and writes nothing.
- **Safety, unchanged** (CLAUDE.md §10): the ledger is personal. No Claude tool reads the new page, with the switch of Settings › Keys & privacy on either (ADR 0310).

Contents: [what exists](#what-exists-do-not-build-it-again) · [what is worth building](#what-is-worth-building-and-what-is-not) · [the formulas](#the-formulas-and-their-proofs) ·
[rounds](#rounds) · [tests](#how-it-is-tested) · [numbers that exist](#the-risk-to-numbers-that-exist) · [questions](#questions-before-the-rounds) · answers ([TX1 and TX2](#the-answers-for-tx1-and-tx2), [TX3](#the-answers-for-tx3), [TX4](#the-answers-for-tx4)) · [beside Phase MG](#working-beside-phase-mg) · [left out](#left-out)

## What exists: do not build it again

| Asked for | Today | Where |
|---|---|---|
| The holdings at a loss, what each saves, and together | The year-end list. It works all year; Today mentions it in December alone | `app/ledger/year_end.py`, `YearEndList.tsx` (ADR 0222) |
| A sale tried out, today beside 1 January, with the fee, the tax in its parts and what stays | Simulate sale | `app/ledger/sale.py`, `ledger_sale.py` (`Desk`), `SaleDialog.tsx` (ADR 0218) |
| A loss against gains, then dividends of the same year, then carried on | `Taxed.added`: a sale's tax is what it adds to its year | `app/ledger/tax.py` (ADR 0194, 0250) |
| A loss bought back within days | The loss at risk, and the saving without it | `app/ledger/bought_back.py` |
| The half-year advance and its reminder | 31 July and 31 January, on Today and in the calendar | `app/ledger/advance.py` (ADR 0225) |
| The last safe day | By the exchange since 2026-12-30: one business day, two in Europe until 11 October 2027 | `safe_day`, `settle_days` in `year_end.py` |
| Forms 1325 and 1324 | The tax papers | `ledger_papers.py` |

**Everything new stands on `Desk` and `Taxed.added`.** A second tax engine is not built.

## What is worth building, and what is not

| Idea | Verdict | Why |
|---|---|---|
| One page of the year: what was realized, what it owes, what could still lower it | **Build** (TX2) | The numbers exist in four places; nobody sees them together |
| Now, or wait: each holding at the days when its tax really changes | **Build** (TX3) | Simulate sale has only today and January, and no "how far may the price fall" |
| What 31 December takes away | **Build** (TX2) | The use of a loss against this year's dividends ends that day, and it is not said as an amount |
| The last day by the kind of security | **Finish** (TX1) | Done for Europe; missing: exchanges' holidays, funds, and a table of its own |
| "What if I put it off to next month" for every sale | **Not as asked** | In the same year and at the same price the tax hardly moves. Only the days where something changes are shown |
| When a carried loss expires | **Only after a source is read** | The code carries it on with no end. The law's words (section 92(b)) were not read in this session |

## The formulas, and their proofs

### The days on which the tax changes
For a holding sold on day $d$, the tax is a function of $d$ that is flat between these days: the last safe day of the year and 1 January; 1 July and 1 January for an account with no tax withheld (the advance's
date); the day the window of a loss bought back closes; and, for a shekel holding, the CPI's publication. The page asks for the tax on both sides of each and shows a day only when the two differ by more
than the **Smallest saving listed** of Settings › Tax.

### How far may the price fall while I wait
Let $N_{\text{now}}(p)$ and $N_{\text{later}}(p)$ be what stays after the fee and the tax at price $p$. Waiting is worth $W = N_{\text{later}}(p) - N_{\text{now}}(p)$ at the same price. The price $p^\ast$ with

$$N_{\text{later}}(p^\ast) = N_{\text{now}}(p)$$

is where a fall has used up the gain of waiting. **It is unique:** a shekel more of proceeds adds less than a shekel of tax, so $N_{\text{later}}$ rises strictly with the price. When the whole gain is taxed at $\tau$, with $U$ units and a fee
of a share $\varphi$ of the sale,

$$p - p^\ast = \frac{W}{U\,(1-\varphi)(1-\tau)} .$$

*Proof.* On that stretch $N_{\text{later}}(q) = (1-\tau)(1-\varphi)Uq + \text{const}$, so $N_{\text{later}}(p) - N_{\text{later}}(p^\ast) = (1-\tau)(1-\varphi)U(p-p^\ast)$, and by its definition this is $W$. The engine solves the general case by bisection; the closed form is a test.

Beside it stands how often the holding moved that much in that many days, from its own past. It is a fact about the past, and not the chance of what comes.

### What doing nothing costs
A loss $L$ not realized is **not lost** on 31 December: it can be sold next year. What ends is its use against **this** year's gains and dividends. With $s$ what it would take off this year's tax:
- If next year has gains or dividends to set it against, it saves then too, and waiting cost only the time.
- If it never has, waiting cost all of $s$.

So the page gives the two ends, $0$ and $s$, and never one number in between, for which nothing is known. The part of $s$ that is **dividend tax** is marked apart: by the code's rule a loss that is realized and then carried on is set against later gains only, no longer
against dividends.

### An advance that is put off
In an account with no Israeli tax withheld, a gain $G$ sold on 30 June has its advance due on 31 July, and one sold on 1 July on 31 January. Putting it off is worth the interest of the advance, $\tau G\big((1+i)^{184/365} - 1\big)$, with $i$ the Bank of Israel's rate, or
one that is typed. In an account with tax withheld the tax leaves with the sale, so there is nothing to put off, and the page says so.

## Rounds

| Round | What | Size | Needs |
|---|---|---|---|
| TX1 | **The dates.** The last safe day of each holding by its exchange, with the exchanges' own holidays; a small table: the trade's day, the settlement's day, the year of each; Tel Aviv, New York, Europe, coins, and an Israeli mutual fund as "ask your bank" | S | — |
| TX2 | **The tax page** (a section at the top of Income & tax): the year so far (gains, losses, dividends, what is owed, what was paid), what could still lower it, and what 31 December ends; each amount opens its sum; links to the year-end list and to Simulate sale, not copies of them | M | TX1 |
| TX3 | **Now, or wait:** a holding on both sides of each day that changes its tax, with the fee, the tax, what stays, the fall that uses it up, and "do nothing" | M | TX2 |
| TX4 | **The close:** a review, a learn page with an example solved by hand, the guide, one demo | S | all |

**Each round leaves:** an ADR; the formulas in the docstring; numbered demo steps in `e2e/demo-tx.spec.ts` with its video; checks of the demo day (all of this phase reads real data: PASS or FAIL, never an amount); at most five steps for the eye; the guide and `controls.json`.

### Where the code goes
- `backend/app/ledger/tax_dates.py` (new): the days of a holding, pure. `settle_days` and `safe_day` move there, and `year_end.py` imports them.
- `backend/app/ledger/wait.py` (new): both sides of a day, and $p^\ast$.
- `backend/app/api/ledger_tax_year.py` (new): `GET /ledger/tax-year` and `POST /ledger/wait`, both on `Desk`. Call `desk.need_dollars()` first (ADR 0299).
- `frontend/src/portfolio/TaxYear.tsx` (new), in `IncomeTab.tsx`.
- `backend/tests/unit/test_broker_safety.py` guards that no Claude tool reads the new endpoints before the switch: add them there.

## How it is tested
- **By hand:** a ledger of three trades and one dividend whose year is worked out on paper.
- **Against what exists:** the page's "could still lower it" is the year-end list's `together`; today and January in "Now, or wait" are Simulate sale's, to the agora.
- **Properties, on random ledgers:** the closed form of $p^\ast$ where it holds; $W = 0$ gives $p^\ast = p$; between two of the days the tax is flat; what this year saves is never above the loss times the highest rate, the surtax included; an exempt account has no days at all.
- **Edges:** 31 December itself; a year whose last day is a weekend or a holiday; a holding with no shekel cost or no price; no dollar rate; a loss bought back; a carried loss larger than the gains; the surtax's threshold crossed by the sale.
- The clock is Israel's, frozen in the tests (`tests/api/rich_ledger.py` has a ledger with a row of every kind).

## The risk to numbers that exist
**No amount should move.** Two things may: dates, when TX1 adds the exchanges' holidays (before and after, on the same inputs, in the ADR), and only if a source shows that a rule in `tax.py` is wrong, an amount: then it is mended apart, with the value before and after.

## Questions before the rounds

| Round | Question | Recommendation |
|---|---|---|
| TX1 | Which markets do you hold? | Tel Aviv, New York, London |
| TX1 | Does your bank report a sale of 31 December by its trade or its settlement? | Its answer (the year-end checks ask it), kept in Settings |
| TX2 | A section of Income & tax, or a tab of its own? | A section at its top: the tabs are nine already |
| TX2 | Should Today mention it all year, or from October? | From October |
| TX3 | How long a wait to show at most? | To the end of January |
| TX4 | Is section 92(b)'s text, on a carried loss, read by then? | It is read before TX2 says anything of an end |

## The answers for TX1 and TX2

Asked and answered on 2026-12-31.

| Question | Answer |
|---|---|
| Which markets? | Tel Aviv, New York, London; also crypto, and an Israeli mutual fund ("ask your bank") |
| What does the bank's answer on a sale of 31 December change? | Dates and warnings only. A field in Settings › Tax, "not known" at first; the ledger goes on counting a sale in its trade's year, so no amount moves |
| Where is the page? | At the top of Income & tax; the rest of the tab stays as it is, and is linked to |
| Which year? | This one, with a choice of the earlier ones. A closed year is a summary, with nothing that could still lower it |
| What was paid? | Two sums, by the account's kind: with tax withheld, about what the bank should have taken, to hold against the bank's; with none, what is left for you to pay after advances |
| A loss that nothing used | Both ways, with the amount: it goes on when a yearly return is filed for the loss's year, else it ends on 31 December. No computation changes |
| When does Today mention it? | In December only, as now |
| Other lines | The gain that could be made this year with no tax; what is left to the surtax's threshold |

**Section 92(b), read on 2026-12-31** ([the Ordinance's text on Wikisource](https://he.wikisource.org/wiki/%D7%A4%D7%A7%D7%95%D7%93%D7%AA_%D7%9E%D7%A1_%D7%94%D7%9B%D7%A0%D7%A1%D7%94)): what a year could not set off is set against capital gains only,
in the years after it one after another, with no last year named, provided a return was filed for the year of the loss. So a carried loss does not expire, and the return is the condition.

## The answers for TX3

Asked and answered on 2027-01-01.

| Question | Answer |
|---|---|
| Where? | A table in **The tax year**, after **Until 31 December**: only holdings that waiting changes by the **Smallest saving listed** or more; a click on a row opens its details |
| Which days? | The next day of each kind, no further than a number of days the user sets in Settings › Tax, 365 at first |
| A different income next year? | An optional field in Settings › Tax; empty: the same income as this year's. It moves **Now, or wait** alone, and no amount that exists |
| A holding at a loss, in January? | Both ends, as in TX2: with no later gains waiting costs all of this year's saving, and with enough of them only the time |
| What is a put-off advance worth? | The Bank of Israel's last rate, with a field beside it for another. On a line of its own, and not in what stays |
| How many units? | The whole holding in the table; the details take fewer units |
| On which past is the fall counted? | All the daily closes the app has, with the first day and the number of periods; too short a past says so |
| The next CPI of a shekel holding? | By a yearly inflation the user types. Empty: today's index is held, and the page says so |

**What the questions corrected above:**
- *What stays* of Simulate sale leaves a loss's saving out, so the two sides of a loss looked the same. Here both sides have it in.
- Waiting may lose. The price then has to **rise** by so much, and the closed form has the later year's rate on the margin in it: none at all for a loss that nothing uses.

**What the building corrected:**
- The CPI's publication is not a day of the table: an index nobody knows cannot be computed. The inflation until the later day is typed.
- Past 1 July the advance itself may differ and not only its date, when a loss of the first half covers the gain there. Both are then said, and no interest is counted.
- The day a loss is no longer near a buy is held against today's sale with that loss refused, as the year's tax is the same when it is counted.

## The answers for TX4

Asked and answered on 2027-01-01.

| Question | Answer |
|---|---|
| The learn page? | One new page, short, with the example worked out and no exercises |
| The example's account? | Only one with tax withheld by its bank. The advance and the set-off between accounts are explained without an example |
| An amount the review finds wrong? | Corrected at once, when it contradicts the law or what the screen itself says, with the value before and after in the ADR and in the summary |
| The paragraph under **Now, or wait**, once there is a learn page? | No change on the screen: the page is in Learn and linked from the guide |

An amount that other pages show too (the year's tax itself, the tax papers, the Planner) is measured and asked about: those were approved in their own phases, and the
question was of this one's.

## The answers for TX5

Asked and answered on 2027-01-01, when the phase was closed: an income of its own for each year ([ADR 0313](adr/0313-an-income-of-its-own-for-each-year.md)).

| Question | Answer |
|---|---|
| The income already typed, of which year is it? | 2026's and on: 2026's surtax is back at once in Tax by year, The tax year, Costs and Decisions, and 2027 has the same number until another is typed |
| A year with no income typed? | It takes the last one typed before it, and the screen says of which year. The years before the first one typed have no surtax |
| Income next year? | One list: next year is a row of it. Until the year ends it moves **Now, or wait** alone, and on 1 January it is the year's with nothing to type again |
| Where is it typed? | In Settings › Tax alone, from 2022 to next year. Beside a year with none, **The tax year** has a button that opens it |

Not asked, and decided here: **0 is a year with no other income,** and not "not counted", as an empty field now says that.

## Working beside Phase MG
Phase MG may be built in another session at the same time. To keep the two apart:

| | MG | TX |
|---|---|---|
| ADR numbers | 0300 to 0309 | 0310 to 0319 |
| Demo steps | 2378 to 2449 | 2450 to 2499 |
| `app.db` | stays at version 21 | stays at version 21 |
| Mostly in | the Planner: `app/planner`, `src/planner`, `docs/guide/planner.md` | the portfolio: `app/ledger`, `src/portfolio`, `docs/guide/portfolio.md` |

Both touch `schema.ts` (run `scripts/gen-api` again after a merge, never mend it by hand), `controls.json`, `docs/adr/README.md`, `ROADMAP.md` and `HANDOFF.md`. Merge `origin/main` before each push, and push small.

**To start a round:** pull `main`, read `CLAUDE.md`, this file and the round's row, ask its questions, then follow CLAUDE.md §9 to its end.

## Left out
- **Which security to buy instead** of one sold at a loss: advice, and the days of a loss bought back are the user's own caution.
- **A family's tax,** two people's losses together: one person uses ChartLab.
- **Filing or paying** anything, and logging in anywhere.
- **Bonds' interest and discount,** which the ledger has no kind for.
