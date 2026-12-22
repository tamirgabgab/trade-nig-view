# ADR 0106 — An employee's income tax by year (ES1)

- Status: Accepted (2026-12-05). Amended 2026-12-22: the 2% counts capital income by itself (below).

## Context
ES3a's Equity compare taxes a section 102 sale's work-income part at the employee's marginal rate, and ES3 and ES4
need the year's tax around a sale. ES0 (ADR 0104) wrote the rules down as text and left the tables, by year, to ES1.
The Israel Tax Authority's monthly withholding booklets (2022–2026) and the National Insurance Institute's pages of
rates and income limits could be read on 2026-12-05. The booklets have no worked examples.

## Decision
- **`backend/app/planner/income_tax.py`**: pure functions over one year's table.
  - `TaxYear`: the annual brackets, the credit point's monthly value, the surtax's threshold and rates (3% and, from
    2025, 2% more on capital income), and the employee's National Insurance and health together (the monthly
    reduced-rate ceiling, the maximum insured income and the two rates), with its sources and a required `verified`.
  - `YEARS`: 2022–2026, copied from the booklets (the monthly amounts times 12) and the NII's pages. Every year is
    `verified=False`, although the sources are official: ES7 checks the copy (the user's decision, 2026-12-05).
  - `year_tax(salary, year, one_time, capital, points, capital_on_top, by_month)` → `Tax(income, capital, surtax,
    insurance)`, and `added_tax`, the difference between the year with an added amount and without it.
  - `RULES`: the engine's modelling choices as ES0's `EquityRule`s, each `verified=False` with its source and the
    user's `choice`.
- **The user's decisions (2026-12-05):**
  - Taxable income: the salary after pension deposits; their credits and deductions are out of scope.
  - Credit points: a field, 2.25 by default (a resident man).
  - The 2% on capital income: capital was the top slice of the year, capital alone above the threshold an option.
    **Changed by the user on 2026-12-22:** capital income alone against the threshold is now the default
    (`capital_on_top=False`), the wording of the Tax Authority's 2026 booklet and the reading of the real portfolio's
    tax (ADR 0218). **Numbers move:** the Equity tab's surtax falls by up to 2% of the capital part, for a year whose
    salary and capital income together pass the threshold (₪721,560); nothing else moves.
  - National Insurance and health on a one-time amount: by the month it is paid (eleven months of the salary and the
    sale month with the amount), the year's twelve ceilings an option.
  - The years: before 2022 the 2022 table; 2027 as 2026 (the freeze of 2025–2027); from 2028 the CPI from 1 January
    2027 without catching up, as M8's ceilings; without a CPI path, an assumed 2% a year. National Insurance was not
    frozen: its limits move from 2026's.
- **The harness:** hand vectors per year (the booklets have no worked examples, so they are computed by hand in the
  test's comments), a scalar golden model built from a second copy of the booklets' monthly table
  (`rtol=1e-9`), a test that every annual amount is 12 times the booklet's monthly one, hypothesis properties
  (non-negative, monotone, the marginal rates bounded, continuous at every bound, by year = by month without a
  one-time amount, the top-slice reading never cheaper), and the years' rules.
- **ES0's constants** (`TOP_RATE`, the surtax's) are tested equal to the 2026 table.
- **Backend only.** The learn page `docs/indicators/income-tax.md` is written in full and marked "Not verified", not
  yet in `CONCEPT_PAGES`: ES3a or ES6 registers it with the screen that uses it.

## Consequences
- ES3a's "From my salary" takes the marginal rate from `added_tax`; ES3 and ES4 tax a year with `year_tax`.
- Adding a year is a `TaxYear` in `YEARS` and its row in the test's monthly table; changing a rule is an ADR and the
  user's decision. ES7 sets `verified=True` after checking the copy.
- Out of scope: pension credits, more credit points than the field, a holder of 10% or more, the self-employed and
  the month's withholding.
