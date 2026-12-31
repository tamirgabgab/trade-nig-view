# ADR 0300 — The fee of repaying a mortgage early, and the return from which investing wins

- Status: Accepted (2026-12-31)
- Round: MG1 of Phase MG ([MG_PLAN.md](../MG_PLAN.md)). Builds on ADR 0021 to 0025 (the apartment's tracks), 0022 (simulated worlds) and 0096 (the tax of a real gain). No change of `app.db`, no
  new dependency, no screen and no route yet: MG2 is the first to use it. No number that existed moves.

## Context
The plan asked for three things before a screen: the loan after a repayment in its middle, the fee the law allows, and the return from which investing the money wins. On 2026-12-30 the Bank of Israel's site
could not be read; now it can, so what the plan left open is settled from the sources below.

The user chose (2026-12-31): a copy of the Bank's average rates in the repository, refreshed by a script, with any value typed over it; both ways the bank may charge for a shorter term, and a switch;
the tax on the real gain; and for a rate that moves, a rate of their own that stays, or a drawn one, from the history of the Bank of Israel.

## What was read
- The [order's consolidated text](https://boi.org.il/media/qy5cow0l/116.pdf) at the Bank of Israel (pages of October 2014 and April 2015) and [Wikisource's](https://he.wikisource.org/wiki/%D7%A6%D7%95_%D7%94%D7%91%D7%A0%D7%A7%D7%90%D7%95%D7%AA_(%D7%A4%D7%99%D7%A8%D7%A2%D7%95%D7%9F_%D7%9E%D7%95%D7%A7%D7%93%D7%9D_%D7%A9%D7%9C_%D7%94%D7%9C%D7%95%D7%95%D7%90%D7%94_%D7%9C%D7%93%D7%99%D7%95%D7%A8)):
  the same sections. **No amendment after 2014 was found**, in either or by a search; that is not a proof that there is none.
- The Bank's [page of average rates](https://www.boi.org.il/information/interestrates/mortgage/): monthly, by the time left, "effective, on a yearly basis", to be used from the day each comes into force.
- The supervisor's own instructions on the discounting (section 9(a)) are given to the banks and were not found.

## Decisions
### The loan after a repayment (`app/planner/prepay.py`)
- `repay` works on `amortize`'s table, on the same rates and index, for every kind of track and every way of repaying. **Lower**: each column times what is left of the balance (a table is linear in it).
  **Shorter**: the household pays what it paid until the loan ends. A repayment of 0 gives the old table bit for bit.

### The fee
- Each part apart: ₪60; 0.1% without ten days' notice; half the index's average monthly change on the 1st to the 15th, of a linked loan; the discounting and its reduction. No notice and the first half of a month can be
  avoided, so neither is taken unless it is asked for.
- **The published rates are effective and the loan's is nominal** (its yearly rate over 12). They are compared only after both are monthly.
- **The rate at the grant is the one for the time left**, as section 7(a) says. A draft of 2013 had the original term; the order does not.
- **When the rates rose, the discounting is below 0 and is set off, whole, against the other parts** (sections 7(b) and 7(c)). The plan had missed it: such a loan pays nothing at all, not ₪60. The total stops at 0,
  since the order gives the borrower nothing beyond the set-off. The set-off has no reduction, which section 8 gives to the fee.
- **Both ways of charging for a shorter term** are given, and `FeeWay` chooses: the dearer one unless the user says otherwise.
- Our reading, not the order's words: the condition of 3(4), that the average at the grant was below the loan's rate, is read as "the lower of the two results", and for a rate that changes it is taken at the last
  change, like the rest of 4(4).

### The average rates (`config/mortgage_rates`, `app/planner/average_rates.py`)
- `scripts/mortgage_rates.py` copies the Bank's two Excel files, from March 2013 (unlinked) and July 2011 (linked). `xlrd` is brought for its run only. It stops on a month that is missing, a date out of order or a
  rate that cannot be, and writes nothing.
- **One date of the Bank's is mended in the script:** August 2026's unlinked rates say they count from 2026-10-31, after September's. The linked file says 2026-09-15.
- The series `mortgage_fixed_unlinked` and `mortgage_fixed_cpi` are not used: they average fixed loans of every term, and the fee needs the rate by the time left, of all loans.

### The bar
- The constant yearly return at which `P` and the fee, invested now, leave what the payments saved leave, each invested when it is saved. The tax is `capital_gains.taxable`'s, deposit by deposit, at the day the loan would have ended.
- **With a tax the two ways of repaying have different bars** (5.53% and 5.58% on the example): a shorter loan saves its payments late, when they have less time to be taxed on. The plan's proof that the way does not matter is
  for no tax and no fee.

### A rate that moves (`app/planner/prepay_data.py`)
- **Constant:** today's Bank of Israel rate or a typed one, and an even inflation, 2% a year unless another is given. It is what the user
  was asked about and chose; the Planner's other tabs start from 2.5%, so MG2 has to say which one its field starts from.
- **Drawn:** the Planner's worlds, blocks of twelve months since 1994, the rate and the index of the same months. The answer is then a range (500 worlds take about a second; how many is the caller's, from Settings › Planner), not a number. The 1990s' rates above 10% are among them,
  and a block may start far from today's rate; it is the Planner's convention everywhere.
- The assumption starts after the repayment. Until it, where nothing is published yet, the last rate stays and prices rise by the yearly inflation given, in both choices, so they agree on
  what is owed on the day and on the fee. **Amended by [ADR 0301](0301-repay-the-mortgage-or-invest.md):** until the repayment prices rise by 2% a year always; what is typed counts from it on.

## What changed in the plan's numbers
The engine and a separate model in 40-digit decimals agree with each other and not with two numbers of the plan's table: the tax on the nominal gain gives **5.70%**, not 5.71%, and the fee of 3% gives **5.12%** (5.1150), not
5.06%. The fee of the example (₪7,092 and ₪14,520) stands for an average rate of 4.00% a year over 12, which the Bank would publish as 4.07%. Published as 4.00%, it is ₪7,761 and ₪15,918. The plan is corrected.

## Tests
A loan of three payments by hand; every kind of track, month and share against a scalar model that goes on with the contract itself; the discounting against schedule 2's formulas as they are written; the bar against the decimal model; the
order's sections one by one; and on random loans, that what is saved is worth what was repaid, that a fee lowers the bar, that the bar is one, and that the fee is never below 0.

## Left out
Loans of the state and supplementary loans (sections 2 and 8(a)), loans in foreign currency (6), the Bank's average rates from before the tables, and a repayment between two payment dates.
