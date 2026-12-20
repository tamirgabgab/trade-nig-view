# ADR 0203 — Rules that move with the market, needs by age and the reverse solvers

- Status: Accepted (2026-12-20)
- Rounds: TY2 and TY3 (`docs/TY_PLAN.md`), in one session; the user's answers are under "Answers (2026-12-20, before
  TY2 and TY3)". No existing number moved: the fixed, percent and target rules give the same arrays bit for bit (a
  snapshot of 1,260 arrays before and after). No new table: the fields live in the Withdraw request and the stored
  Planner state.

## Context
TY1 opened the Withdraw engine's decision block (`app/planner/withdraw.py`) to a rule whose amount depends on the
path. TY2 adds three such rules from the literature; TY3 adds what a retiree owes or receives besides the rule (dated
needs, money coming in, a pension, a personal inflation) and two reverse questions: the capital an income needs, and
how long it lasts.

## Decisions
- **Rules of an amount and rules of a share.** `OWING = {FIXED, TARGET, GUARDRAILS}` owe an amount and sell for it by
  the fixed rule's code; `PERCENT`, `VPW` and `DYNAMIC` take a share of the account. Tax, lots, fees, the apartment and
  the parts apply unchanged to all six.
- **Guardrails (Guyton-Klinger 2006).** The first year owes `rate`·capital (real). Each later year (month 13, 25, …)
  the amount is indexed by the CPI times the personal inflation, unless the skip rule is on and the past year lost
  (the growth of the account measured before any inflow or home sale) and the current rate is above the initial: then
  the real amount drops by that year's index. A current rate above rate·(1 + rail) cuts it by `step`, unless fewer
  than `protect` years are left; below rate·(1 − rail) raises it by `step`. Defaults 5 %, 20 %, 10 %, on, 15 years.
  Rails at infinity give the indexed fixed rule (a property test).
- **VPW.** Each year the monthly amount is the annuity due that, at the assumed real return r, empties the account to
  the bequest B (real) after the plan's months left; held for 12 months. r = 3 %, B = 0. On a flat world at r the
  account ends exactly at B (a test).
- **A floor and a ceiling (`DYNAMIC`).** The percent rule whose real amount may change by at most +rise and −fall a
  year, applied monthly as (1 + rise)^(1/12) and (1 − fall)^(1/12) and capped at the whole account. ±5 % by default;
  no binding limit gives the percent rule bit for bit (a property test).
- **Needs (`Needs(spend, inflow, pension, extra)`).** Arrays of a month each, in shekels of the first day:
  - an inflow is invested at the month's start as a new lot, after the guardrails' growth is measured;
  - the pension (net, typed; its tax stays outside the model) is cash before the rule's sale;
  - a need is spend·CPI·(1 + extra)^(k/12), paid first; a rule of an amount sells for the rest of its amount less the
    pension, so its amount stays the whole income; a rule of a share sells its share plus the need, so the pension adds
    to the income;
  - a need not paid in full fails the month; a new output `spent` (a row's, a summary's, real) counts what was paid.
- **Dates.** One Born on for the whole tab (`retire.birth`) serves the pension's age and both phases. An event's date
  maps to the first month on or after it; repeats every N years; occurrences before the start are skipped. A pension
  without a date of birth is a 422.
- **The reverse solvers** (`withdraw_study.py`):
  - `horizon`: the longest term a share α of the realizations pays through, an order statistic of each one's lasting
    months; always in the response of Run history and Simulate.
  - `capital_for`: the smallest capital with which α of the realizations last, by doubling or halving from the capital
    entered and then bisecting to max(₪0.5, 10⁻⁴ of it); asked with `solve_capital`. Refused when the account is what
    the Market plan accumulated (the capital is not the user's to choose there). Looked for only under a fixed
    amount, a typed target or a dated need (`capital_matters`): a share, guardrails and a target of the first day's
    value scale with the capital, so the review found the search drifting to ₪0.5 or a trillion; there a warning
    says it was not looked for.
  - VPW and a floor and a ceiling read the CPI whatever `indexed` says (the tab shows no such box for them).
  - The largest sustainable amount (`_searched`) stays for the fixed and target rules only.
- **UI.** The rule select gains "Guardrails (Guyton-Klinger)", "VPW" and "A percent with a floor and a ceiling" with
  their fields; a card "Needs and income" (Born on, Pension ₪ a month net, Pension from age, Personal inflation, and a
  table of needs and money in); the box "Find the capital needed"; cards Horizon, Capital needed and Needs paid; a
  year column Needs paid.

## Consequences
- The studies show the income and the objective for the three new rules, with no search, as the percent rule does.
- TY10 (the plan against reality) can read what the rule says now from the same decision block.
- The learn pages `sustainable-withdrawals` and `withdrawals` gain the rules, the solvers and the needs, with worked
  examples pinned by tests.
