# ADR 0118 — The employee-equity phase's close: learn pages, the guide, a review against the rules (ES6)

- Status: Accepted (2026-12-05).

## Context
ES0 to ES5 built the employee-equity phase: the rules (`verified=False`), the income-tax engine, the Equity tab, the
indicator and the compare panel on the chart, the sweep, the ESPP and RSU lots, both plans together, the worlds and
the link to the Market plan. ES0 left three learn pages as skeletons; ES1's income-tax page was written but not
registered. ES6 closes the phase. The user's answers are in `docs/ES_PLAN.md`, "Answers (2026-12-05, before ES6)"
and "Answers (2026-12-05, ES6's review)".

## Decision
- **The learn pages in full.** `espp.md`, `rsu.md` and `section-102.md` follow the planner pages' sections (What it
  answers, Formula, Worked example, How to read it, Where it comes from, Limits), with a symbol table for every
  formula and one worked example each, computed with ES1's engine (2026, a salary of ₪30,000 a month, the dollar
  at ₪3.60). The work/capital split is explained once, on Section 102; the ESPP and RSU pages link it.
- **Registered and linked.** The three pages and `income-tax` join `CONCEPT_PAGES` and the planner pages' section
  test. Each card of the Equity tab links its page (`PlannerLearn`): the year's tax, Both plans, the ESPP plan, the
  RSU plan, and the Worlds (Simulated worlds).
- **"Not verified" stays** on every page until ES7 reads the primary sources.
- **The guide:** an overview of what each part of the Equity tab answers and when, the learn pages' links, and a
  screenshot of the Market plan's deposits from the Equity tab (`planner-market-equity`).
- **One combined demo** in `HANDOFF.md`: the rounds' 62 steps become one path of 16, ES0 to ES6.

## The review against the rules
A read of every ES file against `CLAUDE.md`, the plan and the ADRs. Clean: the numbers on screen (all through
`format`), `verified=False` on every rule and tax year, the safety rules, `espp_price`'s harness, pyright and ruff.
Fixed:
- **A run of the worlds was lost when another view was shown:** the Worlds view unmounted with its running state,
  so coming back offered **Run** again beside the job still going. It now stays mounted, hidden (a test).
- **The lots' table lacked the sale day's rate** that the answer "The currency" asked for: a **Sale rate ₪/$**
  column (empty for a shekel stock and for a lot not sold).
- **The Market plan's deposits from the Equity tab** showed 102-taxed amounts without the "Not verified" note: the
  backend now adds it to the warnings whenever the Equity tab adds deposits (`with_equity`), so the Market plan,
  Withdraw and Two phases all show it (tests).
- **Numbers in the backend's messages** went through f-string specs, not `app.display.fmt` (ADR 0105).
- **Two phases dropped the Equity tab's notes** (a `shortcut:`): they now join its warnings (a test).
- **Leftovers:** an unused source (`_XNES`), `EquityCard` moved to its own file, and exports nobody imports.

Kept as built, by the user's decision (four places where the build had drifted from an earlier answer):
- The ESPP's work part against the 30-day mean before the offering start (answer 9's option, not built in ES3) is
  **dropped**; ES7 brings it back if the law asks for it.
- An RSU grant is **a value** by default (answer 6 said shares).
- The Worlds show **real** shekels by default (ES5 said nominal).
- The Market plan's deposits from the Equity tab are **their own table** under the results (ES5 said rows under the
  user's own).

## Consequences
- The phase is done but for ES7. Every rule, page and screen still says "Not verified".
- A hidden Worlds view is always rendered: its fields' text is in the page while another view shows (tests that
  look for a text use the view's own group), and its saved run and job polling stay live. Accepted: one small form;
  a store for the run's state would cost more than it saves.
