# ADR 0275 — The employee-equity rules read in official documents, and a cost linked to the dollar or the CPI

- Status: Accepted (2026-12-26)
- Round: ES7, by the user's answers of that day (`docs/ES_PLAN.md`, "Answers (2026-12-26, before ES7)"). Amends ADR 0096
  (a study fund above its ceiling), 0104 (the rules), 0106 (the tax tables), 0113, 0114 and 0116 (the lots and the worlds) and 0244
  (the employer's shares and goals). `app.db` stays at version 19, the settings document at 7. No new dependency, no Claude tool.

## Context
ES0 to ES6 rest on tax rules from secondary sources, each `verified=False`. ES7 was to read the primary ones with a script on
the user's machine. The official hosts could be opened from the session after the user approved them, so no script was written.

## What the sources say
All read 2026-12-26; each rule names its documents and their links in `equity_rules.py`, `income_tax.py` and `vehicles.py`.

- **The 15 equity rules hold.** Two needed a change: the second track's name, and what a cost is linked to.
- **An ESPP's work part is against the purchase day's price** (form 926): the user's choice in ES0 was right.
- **Its 24 months start at the purchase** (form 926; circular 18/2018). The form's other choice, the offering's start, is against it.
- **National Insurance is charged on the work part** (section 345A of its law; circular 1460/1479). Leaving it out is against the law.
- **The second track was misnamed.** Section 3(i) does not apply to an employee (102(e)). An ESPP without a trustee is 102(c), and
  its arithmetic is what the model did (form 927).
- **A cost is linked to the CPI, unless the company chose the exchange rate** when it filed the plan, for a share listed abroad
  and priced in its currency (form 926, lines 112–116; circular 1/2024, 4.3.3.8; the definition of the benefit's value in 102(a)).
  The model had only the exchange rate.
- **A study fund's gain above its ceiling is taxed on its real part** (section 3(e4)(1): the part equal to the linkage differences is
  not interest). The model taxed the nominal gain.

The Ordinance's official copy (the National Insurance Institute's) is older than the law. Section 102 and 3(e4) were compared with
Wikisource's current text, which is not official and is never cited as a rule's source.

## Decisions
- **`verified=True` only where a document on an official host, that was read, states the rule.** A test keeps the hosts to a list.
  A rule with a `choice` can be verified: the choice says what the user decided where the law is silent, allows two ways, or the
  form departs from it. Four facts stay `verified=False`: `advance_losses` (RM3), `study_early`, `provident_partial` and
  `provident_recognized`; each says what is missing.
- **Cost linked to: the share's currency (the default) or the CPI.** No existing number moves. With the CPI, $E$ and $W_0$ are in
  shekels of the day they were set and move by $\rho$: $w = \min((W_0 - E)x_0\rho, \max(G, 0))$, $k = G - w$, $G$ the real gain by
  the same `capital_gains.taxable` as every sale (an index rise never makes a loss, a fall never enlarges a gain). Before the 24 months $w =
  \max(G, 0)$: the definition in 102(a) links what was paid then too.
  - It reaches the ESPP, RSU, Together and Worlds results, the deposits sent to the Market plan, and the ledger's employer shares and
    goals (from Settings › Equity). Worlds use each world's own CPI.
  - A lot without a trustee is not linked: only the trustee's forms were read for it.
  - A chart's Equity compare and its Sweep stay in the share's currency: they have no exchange rate and no CPI.
  - A share priced in shekels keeps the currency by default, which is its nominal gain; the plan's note says the law links it.
- **The two choices against the official rule stay**, with a note under the control and in the results. A saved plan keeps working.
- **The track's name is "No trustee, section 102(c)"**; its stored value stays `3i`.
- **A study fund is taxed on the real gain by default; numbers move.** `planner.study_nominal` in Settings › Tax brings the
  nominal one back. On ₪10,000 above the ceiling for 10 years at 7% with prices up 2.5% a year the tax is ₪1,718 and not ₪2,418. The
  cost is a provident fund's `real_cost`, but never below the deposits: a fallen index does not enlarge the gain, so the tick is never the
  lighter choice. The page sends the choice with its request, so a result on screen is marked when it changes.
- **The disclaimers** say when the rules were read and "An estimate, not tax advice". "Not verified" is shown only when the
  engine says a rule it used is not.

## Consequences
- Not modelled, though a form speaks of it: spreading the work part over earlier years, dividends at 25% on shares the
  trustee holds, a transfer that breaks the trustee's terms, an RSU without a trustee, a controlling holder. January 2025's employee rate
  of 12.16% is taken as February's 12.17%.
- A plan's own approval and its trustee's statement come before this model. Only they say which linkage the company chose.
- Tests: the golden scalar models of the lots and the worlds run with both linkages, a property holds the linked parts to the real
  gain, and every API test of the time before ES7 is held to its old answer with the new texts alone changed (`tests/api/es7_notes.py`).
