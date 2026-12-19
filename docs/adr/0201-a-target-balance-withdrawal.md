# ADR 0201 — A target-balance withdrawal

- Status: Accepted (2026-12-19)
- Round: TY1 (`docs/TY_PLAN.md`); the user's answers are under "Answers (2026-12-19, before TY1)". No existing number
  moved: the fixed and percent rules give the same arrays bit for bit (a snapshot of 684 arrays before and after).
  No new table: the rule's fields live in the Withdraw request and the stored Planner state.

## Context
The Withdraw engine (`app/planner/withdraw.py`) owed a month by two rules: a fixed net amount and a percent of the
account. TY1 asks for a rule whose amount depends on the balance: take what is above a target, and below it put money
in from outside (a negative withdrawal), up to a cap.

## Decisions
- **`Rule.TARGET`** with the plan's new fields `target` (None: the account's value on the first day, per
  realization), `low`, `high` (inf by default), `cap`, `floor` and `monthly`. Decision months are 1, 13, 25, … (every
  month when `monthly`); the amount w = clip((V/x − T)/n, low, high), with x the CPI since the first day when indexed
  (else 1) and n = 12 or 1, is held real until the next decision. A positive w is owed as a fixed amount w·x and sold
  for by the fixed rule's code, so tax, lots, fees, the apartment and the parts apply unchanged. `low = high = A` is
  the fixed rule (a property test).
- **Injections.** A negative w wants |w|·x less the month's own free cash (rent, the account's cash, after the fee
  and any debt): the rent pays first. What comes from outside is clip(wanted, 0, cap·x); it pays the fee before any
  sale, and the surplus buys the mix at the buy commission as a new lot with its own cost, sold last. An injection is
  never taxed (a property with a target no account reaches).
- **Failure** for this rule: a month that wants more than the cap, ends below `floor`·x, or is not paid in full;
  `depleted` is the first failed month (a target plan can fail and then pay again, so the fixed rule's "the run of
  short months to the end" would hide it).
- **Lots.** A target run always uses the known-lots path (`_Running`): with no lots given the capital is one lot, and
  a slot per month is reserved for the injections. Its running totals are now kept lazily up to the last slot used
  (`top`, `_settle`): the same sums in the same order, so the fixed rule on lots is unchanged bit for bit, and a
  target run of 1,000 × 600 months fell from 8.4 s to 2.3 s. `invest` divides units by a fund part's scale.
- **New outputs** (additive, defaults 0): a row's `injected`; a summary's `injected`, `injected_real`,
  `injected_pv` (at the objective's discount rate, ADR 0199), `largest_injection`, `months_injecting` and
  `flow_real` (taken less injected, real); a realization's `injected_real`; a study's `injections` (the share that
  injects, the median, the 95th percentile, the largest month, the median months).
- **The targets that last** refine the user's "the largest target that lasts". A target of 0 sells everything in the
  first year, so lasting gets easier as the target rises, until it asks for more than the cap; when `low ≥ −cap` the
  cap never binds and every higher target lasts too. So `targets()` returns the lowest target that lasts in the
  share asked (bisection to max(0.5, 0.001·value)) and the highest only when `low < −cap`; (None, None) when none
  does. Without the cap binding, lasting is monotone and the lowest is found by doubling from 1,000. With it the
  window can be narrower than a doubling (the review found that doubling stepped over one), so it is looked for
  outward from the median starting value in steps of 2^(1/4), from an eighth of it to eight times it, then each
  end by doubling past it; a window narrower than one such step can still be missed. Run history, Simulate and both phases show them where the fixed rule shows its sustainable amount.
- **UI.** The rule's select gains "What is above a target balance" with Target balance ₪, Least ₪ a month, Most ₪ a
  month (0: none), Injection cap ₪ a month, Floor ₪, Rises with the CPI and Decide every month. The results lead
  with "The plan fails" or "Lasts", then Injected and the net cash flow; the chart adds an "Injected a month" panel
  when any month injected, and the years an Injected column.

## Consequences
- TY2's rules (guardrails, VPW, a floor and a ceiling) plug into the same decision block.
- A target run is slower than a fixed one on a single lot, since it always runs on lots (2.3 s against 0.16 s for
  1,000 realizations of 600 months, three assets).
- The learn page `withdrawals` gains the rule, its failure and a worked example pinned by a test.
