# ADR 0104 — Employee equity's tax rules from the secondary sources (ES0)

- Status: Accepted (2026-12-05).

## Context
Phase ES (`docs/ES_PLAN.md`) models an employee's ESPP and RSUs under section 102. Every number of ES1, ES3a–ES3c,
ES3 and ES4 rests on a set of tax rules. The Israeli sources gathered on 2026-12-04 are secondary only (advisers'
and lawyers' guides, calculators, the press; the US limits cite the U.S. Code), and their pages could not be opened
from that session. The user moved the reading of the primary sources to ES7 and asked that ES0 write the rules down
from what was gathered, each `verified=False` with its source. Some of them rest on rules M4 and M5 already read from official documents.

## Decision
- **`backend/app/planner/equity_rules.py`** holds 15 rules (`RULES`): the 102 split (`split_work`, `split_capital`),
  the surtax, the RSU's and the ESPP's work-income parts, the holding period, the early sale, the tax event, the
  capital loss, National Insurance and health, the 3(i) track, a foreign share, the 2026 brackets, the credit point
  and a US §423 plan's limits.
- **A rule is an `EquityRule`**: `id`, `rule`, `sources` (one or more `Source(name, url)`), `verified` (required, no
  default: a rule cannot be written without saying it), `choice` (the user's decision where the sources disagree, with
  its date: the form's default), `see` (the official rules it rests on), and `read` ("searched 2026-12-04, page not
  opened"). Every rule is `verified=False`.
- **A source is cited only where its title is about the rule.** A rule no title covers (`espp_work`,
  `capital_loss`, `track_3i`, `foreign_share`) cites the general guides (KPMG, NASPP). The exact attribution is
  ES7's.
- **No duplicates of the official rules.** A rule that rests on one already read names it in `see` and keeps it
  `verified=True` where it is, and a number it repeats is tested against that rule's text: `capital_gains.rate` (25 %, 30 %), `capital_gains.surtax`, `capital_gains.set_off`,
  `capital_gains.currency_index`, and `vehicles.study_frozen` (the freeze of 2025–2027). A test fails if a `see`
  names a rule that does not exist or is not verified.
- **The user's decisions of 2026-12-05:**
  - A holder of 10 % or more (30 % on the capital part) is out of scope: the model keeps 25 % and says so.
  - An early sale makes the whole gain over the price paid work income at the marginal rate (confirmed).
  - The work-income part of a foreign share is turned into shekels at the sale day's exchange rate; the purchase or
    grant day's is an option on the form.
- **The numbers.** The few constants ES3a needs sit beside the rules (`CAPITAL_RATE`, `TOP_RATE`, `HOLDING_MONTHS`,
  `REFERENCE_DAYS` and the surtax's), and a test ties each to its rule's text. The brackets, the credit
  point and National Insurance stay text: their tables, by year, are ES1's `income_tax.py`, which also settles the
  years before 2026 and after the freeze.
- **Backend only.** No endpoint and no screen; ES2 and ES3a show the rules. The learn pages `espp`, `rsu` and
  `section-102` are skeletons marked "Not verified" in `docs/indicators/`, not yet in `CONCEPT_PAGES`: they are
  registered and linked when ES3a or ES6 writes them.

## Consequences
- ES1 and ES3a import the constants and cite the rules by id; changing a number is an ADR and the user's decision.
- ES7 checks every rule against the Ordinance, the circulars and rulings and the National Insurance rulings, sets
  `verified=True` or changes the rule with an ADR, and updates the pages' notes.
