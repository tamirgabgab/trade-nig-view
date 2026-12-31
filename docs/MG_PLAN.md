# Phase MG — Repay the mortgage early, or invest (plan)

- Status: **built, MG1 to MG5** (2026-12-31, [ADR 0300](adr/0300-the-early-repayment-fee-and-the-bar.md), [ADR 0301](adr/0301-repay-the-mortgage-or-invest.md), [ADR 0302](adr/0302-the-repayment-from-every-start-in-history.md), [ADR 0303](adr/0303-refinance-the-mortgage.md),
  [ADR 0304](adr/0304-what-the-review-of-phase-mg-corrected.md)); the review is [MG_REVIEW.md](MG_REVIEW.md). It waits for the demo and for the user's approval.
- Asked for by the user on 2026-12-30, as one of four directions: early repayment, refinancing and a shorter term against leaving the money
  invested; linked and unlinked tracks, a variable rate, the fees, the rate a point up or down, and the return at which investing wins, with a proof.
- **In theory.** The user has no mortgage now. So the phase starts from an example loan that is typed, and a real loan is one more way
  to start, not a condition. It answers "what would be right", also before a mortgage is taken.
- **Safety, unchanged** (CLAUDE.md §10): it computes and shows. It is not financial advice, and the screen says so. What it reads of the portfolio stays
  out of every Claude tool.

Contents: [what exists](#what-exists-and-what-is-missing) · [the answer in one line](#the-answer-in-one-line-and-its-proof) · [the fee](#the-fee-by-the-law) ·
[refinancing](#refinancing-what-the-fee-leaves) · [rounds](#rounds) · [numbers that exist](#the-risk-to-numbers-that-exist) · [questions](#questions-before-the-rounds) · [left out](#left-out)

## What exists, and what is missing

| Needed | Today | Missing |
|---|---|---|
| The table of a track: fixed, prime, variable, linked or not; four ways to repay | `app/planner/mortgage.py` (`Track`, `amortize`) | A payment in the middle of it, with a shorter term or a lower payment after it |
| A mortgage of several tracks | `combine`, up to three in the Apartment tab | Which track to repay first |
| The fee | One typed percent of the balance, at the apartment's sale (`HomePlan.early_repayment`) | The fee the law allows, computed from the rates and the time left |
| An account with fees and the law's tax | `app/planner/market.py`, `capital_gains.py` | — |
| The tax of selling what is held now | `app/ledger/sale.py` (`Simulate sale`) | Its place in this comparison |
| Refinancing | `Refinance` in `app/planner/constant.py`: one shift of the rate at a typed cost, inside **At constant rates** | On its own, with the law's fee |
| The mix's past, and simulated worlds | `study.py` (every start), `paths.py` | Against a loan instead of a second plan |
| Today's portfolio on the past | `app/ledger/tail.py`, `stress.py` (since 2000, with stand-ins) | Monthly growth, to set beside the breakeven |
| A loan's balance from the bank | Net worth › loans (DH4) | A button that starts from it |
| Average rates of new mortgages | Two series of the Bank of Israel: fixed, unlinked and linked | The rates the fee is computed with, by the time left |

## The answer in one line, and its proof
**Investing beats repaying exactly when the account's yearly return, after its costs, is above the loan's effective rate.** Fees of repaying lower that bar; tax
on the account raises it.

Let $r$ be the loan's monthly rate, $B$ its balance and $a_1, \dots, a_n$ the payments left, so $\sum_k a_k (1+r)^{-k} = B$. Repay $P \le B$ now, at a
fee $c$. Whatever is chosen after it, a shorter term or lower payments, the loan that is left is worth $B - P$ at the rate $r$. So the payments saved, $s_k \ge 0$, satisfy

$$\sum_k s_k (1+r)^{-k} = P .$$

Both options take the same money out of the household every month: one leaves $P + c$ in an account that grows by $g$ a month; the other puts $s_k$ into the same account
as it is saved. At the end,

$$D(g) = (1+g)^n\,\big[P + c - S(g)\big], \qquad S(g) = \sum_k s_k (1+g)^{-k}.$$

$S$ falls strictly as $g$ rises, and $S(r) = P$. Therefore:
1. **With no fee, $D(g) = 0$ exactly at $g = r$**, and investing is ahead exactly above it. The size of $P$, the time left and the choice between a shorter term and a lower
   payment do not matter.
2. **A fee $c > 0$ lowers the bar:** the only root $g^\ast$ solves $S(g^\ast) = P + c$, and $g^\ast < r$.
3. **A tax at the end raises it.** With a rate $\tau$ on the nominal gain and $c = 0$, $D = 0$ becomes
   $(1+g)^n\,[P - S(g)] = \frac{\tau}{1-\tau}\big(\sum_k s_k - P\big)$. The right side is the interest saved, above 0. The left side is not above 0 up to $r$, and rises
   from 0 without a bound after it. So there is one root, and it is above $r$.
   The proof is for a tax on the nominal gain. With the tax on the real gain it holds when prices rise evenly, and may fail by a little when they jump.
4. **A linked track** is the same in real terms: its payments divided by the index are those of an unlinked one, so the bar is a **real** return of $r$.
5. **A rate that moves** (prime, variable) has no single $r$: the bar is the constant $g$ that solves $D(g) = 0$ on the path of the rate assumed. It is shown with that path, never
   without it.

**An example** (computed for this plan, to be repeated by the engine's tests): a fixed, unlinked rate of 4.80% with 20 years left.

| The case | Yearly return needed |
|---|---|
| No tax, no fee: the effective rate, $(1 + 0.048/12)^{12} - 1$ | 4.91% |
| 25% on the nominal gain | 5.70% |
| 25% on the real gain, prices rising 2% a year | 5.53% |
| The same, and a fee of 3% of what is repaid | 5.12% |

These are for lower payments, or all of the loan. With a tax, repaying ₪100,000 of ₪500,000 for a shorter term has a higher bar: 5.81%, 5.58% and 5.37%. (Corrected in MG1, by the engine and by a
separate model: the table said 5.71% and 5.06%.)

**Money that is already invested** has a bar of its own. Taking $P$ out pays the tax of its gain now instead of at the end, so repaying costs more than $P$ and the bar is lower. It
is computed by the engine that sells real lots, not by a formula of its own.

**What the bar is not.** Repaying earns the loan's rate for certain. A portfolio's return is not certain, so "history was above the bar on most starts" is not "investing is better". The
screen puts both beside each other: the bar, how often it was passed, and how far below it the bad starts ended.

## The fee by the law
The source is the Banking Order (Early Repayment of a Housing Loan), 2002, as amended, read on 2026-12-31 in the [Bank of Israel's consolidated text](https://boi.org.il/media/qy5cow0l/116.pdf) and before it in
[Wikisource's text](https://he.wikisource.org/wiki/%D7%A6%D7%95_%D7%94%D7%91%D7%A0%D7%A7%D7%90%D7%95%D7%AA_(%D7%A4%D7%99%D7%A8%D7%A2%D7%95%D7%9F_%D7%9E%D7%95%D7%A7%D7%93%D7%9D_%D7%A9%D7%9C_%D7%94%D7%9C%D7%95%D7%95%D7%90%D7%94_%D7%9C%D7%93%D7%99%D7%95%D7%A8)),
whose last mark of an amendment is of 2014 too.

| Part | What it allows | Section |
|---|---|---|
| Operational | Up to ₪60, once | 3(1) |
| No notice | 0.1% of what is repaid, with less than 10 days' notice; not when the same bank lends again for it | 3(2) |
| Discounting, by the average rate at the repayment | When that rate $A$ is below the loan's $R$: at most $\mathrm{PV}_A - \mathrm{PV}_R$ of the payments left | 3(3), schedule 2 |
| Discounting, by the average rate at the grant | When that rate $C_0$ was below the loan's: at most $\mathrm{PV}_A - \mathrm{PV}_{C_0}$ | 3(4) |
| Which of the two | The lower one, where both apply | 3(5) |
| When the rates rose | The discounting is below 0, and is set off against all the other parts: the fee may be nothing | 7(b), 7(c) |
| A linked loan repaid on the 1st to the 15th | Half the average monthly rise of the index over 12 months, of what is repaid | 5 |
| A rate that changes | None of the discounting when it changes once a year or more often; else only to its next change; on the day it changes, the operational part alone | 4 |
| A part of the loan, and lower payments after it | The formula on that share of the loan | schedule 2, part 3(2) |
| A part of the loan, and a shorter term after it | The bank chooses: the same share of the whole fee, or the formula on the last payments alone, which are far away and cost more to discount. On the example of ₪100,000 out of ₪500,000 (4.80%, 20 years, an average rate of 4.00% over 12, which is published as 4.07%) it is ₪7,092 against ₪14,520 before the reduction | schedule 2, part 3(1) |
| The reduction, of the discounting alone | 20% from three years after the grant, 30% from five | 8(b) |

- **Prime** is not named in the order. It changes more often than once a year or on days not known ahead, so it pays no discounting (section 4(2)).
- **Settled in MG1:** no amendment after 2014 was found. The average rates by the time left are on the [Bank of Israel's page](https://www.boi.org.il/information/interestrates/mortgage/), as effective
  yearly rates; a copy is in `backend/config/mortgage_rates`, refreshed by `scripts/mortgage_rates.py`, and any value can be typed over it. The supervisor's instructions on the discounting
  (section 9(a)) were not found: the engine follows schedule 2's formulas.
- The fee is an estimate of the most the law allows. The bank's own statement decides.

## Refinancing: what the fee leaves
When the average rate $A$ has fallen below the loan's $R$, the fee before its reduction is $F = \mathrm{PV}_A(\text{payments left}) - B$. Refinance the balance $B$ for the time left at a new
rate $q$, with a reduction $d$ of the fee. At the average rate, the gain is

$$\underbrace{\mathrm{PV}_A(\text{old}) - \mathrm{PV}_A(\text{new})}_{\text{saved}} - (1-d)F = d\,F + \big(B - \mathrm{PV}_A(\text{new at } q)\big).$$

The last bracket is 0 at $q = A$ and above 0 only for $q < A$. **So a fall of the rates alone gives a refinancing only the reduction, $d F$;** the rest has to come from a rate better than the
average, or from a fee that is lower by section 3(4). It also says when waiting pays: at three and at five years from the grant. This is what MG4 shows, and its test is the identity above.

## Rounds

| Round | What | Size | Needs |
|---|---|---|---|
| MG1 | **The fee and the bar.** `app/planner/prepay.py`: a repayment in the middle of a track, shorter or lower; the fee by the law, each part apart; the breakeven return, without and with tax. No screen | M | — |
| MG2 | **The Mortgage tab** of the Planner: the loan (an example that is typed, the Apartment tab's, or a loan of Net worth), the amount, the date; three options side by side (repay and shorten, repay and lower, invest); the bar and its parts; money that is new or taken from the portfolio with its tax | L | MG1 |
| MG3 | **Against history.** The option's mix, or today's portfolio since 2000, on every start: how often it passed the bar, and how far below it the worst tenth ended; the Bank of Israel's rate a point up and down; which track to repay first | M | MG2 |
| MG4 | **Refinancing:** a new rate, a new term, the fee paid in cash or added to the loan; from which rate it pays, and what waiting for the next reduction is worth | M | MG2 |
| MG5 | **The close:** a learn page with an example solved by hand, a review of the phase, the guide, one demo | M | all |

**MG2 is done** (2026-12-31, [ADR 0301](adr/0301-repay-the-mortgage-or-invest.md)), **MG3** (2026-12-31, [ADR 0302](adr/0302-the-repayment-from-every-start-in-history.md)) **MG4** (2026-12-31, [ADR 0303](adr/0303-refinance-the-mortgage.md)) and **MG5** (2026-12-31,
[ADR 0304](adr/0304-what-the-review-of-phase-mg-corrected.md), [MG_REVIEW.md](MG_REVIEW.md)).

**What each round leaves:** an ADR; the formulas and their proof in the docstring; numbered demo steps, automated in `e2e/demo-mg.spec.ts` with its video; checks of the demo day where real data is read
(MG2 and MG3: the portfolio's tax and its mix); at most five steps for the eye; the guide.

### How it is tested
- **By hand:** the example above, and a loan of three payments worked out on paper.
- **A scalar model** of every schedule after a repayment, month by month, against the engine (`rtol=1e-9`).
- **Properties, on random loans:**
  - the payments saved are worth $P$ at the loan's rate, shorter or lower;
  - with no tax and no fee the bar is the effective rate, whatever the amount and the term;
  - a larger fee lowers the bar, a larger tax raises it, and at the bar the two options end equal;
  - repaying 0 changes nothing, and repaying all of it ends the loan;
  - a linked track's bar in real terms is the unlinked one's;
  - the fee is never below 0; its discounting is 0 for prime, and not above 0 for a loan below the average rate;
  - refinancing at the average rate gains exactly $dF$.
- **Edges:** a rate of 0, one payment left, a grace period, a balloon, a repayment on the day the rate changes, a track that ended, a return below 0, amounts above the balance.
- **Against what exists:** a repayment of 0 gives `amortize`'s table bit for bit.

## The risk to numbers that exist
**None should move.** `mortgage.py`, the Apartment tab's typed fee, **At constant rates** and Net worth stay as they are; the new engine calls them. If a review finds that an existing number is wrong, it is mended
apart, with the value before and after on the same inputs.

## Questions before the rounds
Asked in Hebrew before each round, with a recommendation:

| Round | Question | Recommendation |
|---|---|---|
| MG1 | The average rate of the fee: typed, or from the Bank's tables? | **Answered 2026-12-31:** a copy in the repository and a script; always editable |
| MG1 | A shorter term: which of the bank's two ways to show? | **Answered:** both, and a switch (the dearer one at first) |
| MG1 | The tax of the money that is invested | **Answered:** 25% on the real gain, 2% inflation unless it is changed |
| MG1 | The rate in the years ahead, for prime and variable tracks | **Answered:** the user's choice: a rate that stays, or drawn from the Bank of Israel's history, which gives a range |
| MG2 | A tab of its own, or a part of Apartment? | **Answered 2026-12-31:** a tab of its own; a button in Apartment and one in Net worth open it with their loan |
| MG2 | The example loan to open with | **Answered:** three tracks, a third each: fixed, prime, and a CPI-linked rate that changes every five years; ₪1,000,000 left for 20 years |
| MG2 | The inflation it starts from | **Answered:** 2% a year, as in MG1, and not the Planner's 2.5%; the screen says so |
| MG2 | The inflation until the repayment, where the index is not published yet | **Answered:** 2% a year always; what is typed counts from the repayment on |
| MG2 | Money taken from the portfolio: from what? | **Answered:** the user picks one holding; the app computes the units that leave the amount after the fee and the tax |
| MG2 | The return of the money invested | **Answered:** a number of the user's (6% at first), with a chart of the difference by the return |
| MG2 | From which track is it repaid? | **Answered:** one track, which the user picks; the tracks are compared in MG3 |
| MG2 | The rate ahead, for prime and variable tracks | **Answered:** it stays (editable); a button draws worlds, which adds a range |
| MG3 | The portfolio's own past return, or today's mix over a long past? | **Answered 2026-12-31:** a mix that is picked, and today's portfolio since 2000 with its stand-ins |
| MG3 | Where does the sweep over the starts go, with its histogram? | **Answered:** a sweep of its own in Mortgage; in Compare a histogram is added to **Run history**, whose numbers stay |
| MG3 | The rate of a loan moved to another time | **Answered:** the typed one plus the move of the Bank of Israel rate; prime follows by itself, a linked track keeps its real rate; a switch keeps today's rates |
| MG3 | The fee at each start | **Answered:** computed for each: the average rates move with the Bank of Israel rate too, an estimate |
| MG3 | What the sweep runs over | **Answered:** the start; the length; and the histogram is split by the Bank of Israel rate on the start's day |
| MG3 | A length other than the loan's | **Answered:** every loan of a sweep has one length and only its start moves (1990-2010 up to 2000-2020 and all between); so a sweep of 10 years is of loans with 10 years left, never of a longer one stopped on the way |
| MG3 | The mix of the sweep | **Answered:** the Market tab's assets, weights and fees |
| MG3 | How today's portfolio is held through the years | **Answered:** back to today's weights every month |
| MG3 | What the histogram shows | **Answered:** a choice: shekels of the start's day (investing ahead or behind), or points of yearly return above or below the one needed |
| MG3 | Which track first | **Answered:** the same amount from each track, no split |
| MG4 | The fee: paid in cash, or added to the new loan? | **Answered 2026-12-31:** a choice, cash at first |
| MG4 | One track, or the whole loan? | **Answered:** the tracks that are marked, each with its own new rate and term; a row for each and one for all |
| MG4 | May the kind of a track change (fixed to prime, linked to unlinked)? | **Answered:** the same kind at first, and another can be picked |
| MG4 | What says that it pays? | **Answered:** the value today by the average rate of new mortgages, as the fee's own discounting; beside it what is paid in all, and when the fee is back |
| MG4 | An appraiser, opening a file, registration | **Answered:** one field for all of them, ₪0 at first |
| MG4 | Waiting for the next reduction | **Answered:** at rates that do not move, and how many points the offer may rise until then |
| MG4 | A sweep over history here too? | **Answered:** yes: a loan taken in every month since 2013 and refinanced after some years, with a histogram |
| MG4 | The new rate it opens with | **Answered:** today's average |
| MG5 | One learn page or two? | **Answered 2026-12-31:** two: repay or invest, and refinancing |
| MG5 | Exercises to solve alone? | **Answered:** three, one for each subject (the fee, the return needed, refinancing), with their answers at the end |
| MG5 | The early-repayment fee that Apartment, Withdraw and Net worth type as a percent, beside the law's fee here | **Answered:** the typed one stays, with a line that points to Mortgage |
| MG5 | The CPI-linked variable track moves with the Bank of Israel's rate in the table of tracks: keep it? | **Answered:** yes, with a note that it is an estimate |
| MG5 | What the review found, each measured before and after: a later day's fee; an unlinked variable rate in the history of refinancings; a linked one there; today's rate at every start, and a typed average | **Answered 2026-12-31:** corrected by the law; corrected to agree with the answer of the tab; a linked one stays, with a note; both corrected |

## Numbers kept for this phase
ADR 0300 to 0309 and demo steps 2378 to 2449; `app.db` stays at version 21. Phase TX, which may be built at the same time, has its own
([TX_PLAN.md](TX_PLAN.md#working-beside-phase-mg)).

## Left out
- **Choosing a mortgage's mix, and the Bank of Israel's limits on it** (the share that is prime, the payment against the income): another question, for before the loan.
- **Loans of the state** (`הלוואה מוכוונת`), which have no fee, and the reductions of a supplementary loan (section 8(a)).
- **Insurance** of the mortgage, and what a bank gives for keeping an account.
- **Offers of banks:** none is read; the rate of a refinancing is typed.
- **The other directions of 2026-12-30:** a tax page for the whole year is Phase TX ([TX_PLAN.md](TX_PLAN.md)), and life scenarios in the Planner (LS) are planned later. A family view (FM) is not made now: one person uses ChartLab.
