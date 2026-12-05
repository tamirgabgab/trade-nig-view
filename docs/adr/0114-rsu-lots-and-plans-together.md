# ADR 0114 — RSU lots and both equity plans taxed together (ES4)

- Status: Accepted (2026-12-05).

## Context
ADR 0113 built one lot engine with the ESPP as its first source. ES4 adds the RSU and the view the engine was built
for: both plans' lots taxed a year at a time together, so a year's work income from both shares its brackets. The
ESPP's and the RSU's stocks are set apart (ES2) and may differ: another currency, other trading days.

## Decision
- **The engine splits at the seam** (`equity_lots`): `split` takes one stock's bars and gives each lot its sale (or
  valuation) time, price, rate, proceeds, work and capital parts and 3(i) discount; `tax_lots` takes the parts
  only, so the splits of two stocks are joined (`join`) and taxed together. `settle` is the two for one stock. No
  union time axis and no 2-D price arrays: the year's tax is the only thing the stocks share. The unsold layer goes
  on the latest year an unsold lot is valued in. This was a refactor commit first, with every ES3 test unchanged.
- **The RSU source** (`rsu_lots`): `grants` grants a year apart from the start (each `add_months` from the start,
  made while its day is on or before the last bar), each `grant` shares or a value turned into shares at its grant
  value $A_g$, the mean of the 30 trading days before its day (`espp_price.rsu_reference`). Tranche $j$ of
  $J = 12Y/f$ vests $n_g/J$ shares on $\max(g + f(j+1), g + \text{cliff})$ months from the grant, on the first bar
  on or after that date (so the quick rule never sells before the vest); tranches on one date are one lot, and
  the lots are in vest order (then grant). Fractions of a share are kept. A vest after the last bar is counted as unvested shares, not a lot; a grant with
  fewer than 30 earlier days is skipped and said. A lot pays nothing, its 102 reference value is $A_g$, and its 24
  months run from the grant (102, the deposit with the trustee), so `settle`'s split already gives the RSU rule.
- **The index for an RSU lot**: its net if sold on the vest day, with the RSU's lots taxed alone (`at_vest`,
  carried in `Lots.invested`); an ESPP lot's is its spent shekels. A year's tax reads every vest in it, so the
  curve recomputes it at each point from the bars up to it (`Holding.vest_net`; no later vest moves an earlier
  point), while the lot table, read at the last bar, uses the whole history.
- **The curve** runs on every holding's bars by time (`Holding`, the union of their month ends), each holding
  truncated at the time and all of them taxed together.
- **API**: `/api/planner/equity-plan` takes `espp`, `rsu` or both (one at least); one response shape, so each plan
  alone and Together are the same code path. Lots carry `kind`, `symbol`, `currency` and `start` (the offering's
  start or the grant); the summary carries `unvested` and, with both plans, `apart_tax` (each plan's lots taxed
  alone); a rule is `chosen` when it is every plan's; `hold_years` is null when the plans differ, and so is the
  summary's `shares` when their stocks differ (two stocks' shares do not add up).
- **The frontend**: under the salary, a **Both plans** card (the compared index and National Insurance, moved from
  the ESPP card) and **Plan** tabs (`Tabs`, ADR 0112): **ESPP**, **RSU** and **Together**. One results view serves
  the three, its columns fitted to the plan; the RSU's settings are kept in `chartlab.equity` beside the ESPP's.
- **Verification**: hand vectors (the schedule, a cliff between tranches, a weekend vest, the grant value, the
  unvested and the skipped, the RSU split, two stocks taxed together in either order), the scalar golden model
  extended with a calendar walk of the vests and both plans' lots on one stock taxed together, every rule, every
  daily data set, `rtol=1e-9` (the ESPP's golden vectors unchanged), and properties (no lookahead for the vests
  and for the curve's points, the index leg included, every granted share vested or unvested, both plans' tax adding up to the years' in either order).

## Consequences
- Selling both plans in one year costs more than the sum of each alone; Together shows both numbers.
- Choices made here, not asked: a vest on a non-trading day vests on the next bar; tranches keep fractions;
  an RSU's value is from the daily close only (the chart's other sources are not offered); the index amount of an
  RSU lot is taxed with the RSU's lots alone; the selected Plan tab is not kept across a reload.
- Every rule stays `verified=False` (ES7); `rsu_work` joins the rules the lots apply.
