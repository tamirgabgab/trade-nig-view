# ADR 0216 — A year's losses by where they came from, by rules the user sets

- Status: Accepted (2026-12-21); amended by ADR 0250
- Round: RM0, the first of Phase RM ([RM_PLAN.md](../RM_PLAN.md), "Answers (2026-12-21, before RM0)"). Extends ADR 0096
  (the Planner's tax by year) and ADR 0194 (the real portfolio's). **Numbers move by the user's decision**: the Income &
  tax tab's years, past ones too, and a Planner plan taxed every year. `app.db` goes to schema version 10.

## Context
`capital_gains.settle` netted a year's gains and losses in one pool, then set a loss against every dividend. Read at
its source, the law does three things it did not:
- a loss on an asset abroad is spent first on gains **and dividends** from abroad, and only then on Israeli gains
  (section 92(a)(3) of the Income Tax Ordinance; Income Tax Circular 10/2025, 3.8 and 6.1), before the credit for the
  tax withheld abroad (6.3);
- a loss is carried only after every set-off of its own year was used (4.2);
- what a mutual fund paid out takes no loss (3.7; the Ordinance taxes it in a section of its own, 125B1).

So a year could show less tax than the law. The user holds an Israeli company that trades in New York, where the
currency and the exchange both say "abroad" and the law says Israeli (section 89(b)(3)(c)).

## Decisions
- **One engine.** `settle(year, carried, dividends, dividend_rate, rules)` takes the year's results in four sums (gains
  and losses, in Israel and abroad) and each dividend with its rate, whether it is from abroad and whether an Israeli
  fund paid it. The ledger and the Planner call it; neither has a rule of its own.
- **The order**, by the law: a net loss abroad on the dividends from abroad (also those Israel took nothing from: that
  part returns nothing); the rest with the Israeli results; a loss left on the dividends taxed in Israel, the most
  taxed first; then carried. Beyond the loss from abroad the law fixes no order (6.1).
- **`LossRules`, five switches**: `set_off`, `foreign_first`, `dividends`, `funds`, `carry`. Three presets: **By the
  law** (the default); **Strict** (no dividend tax back, nothing carried); **Lenient** (one pool, a fund's payouts too),
  which is the code before this round bit for bit. Under Strict a loss abroad still goes to the dividends from abroad
  first and only the refund is dropped: skipping them would tax less than the law.
- **Settings › Tax**, a section of its own (the user's request): the two rates, the capital gain's base and the loss
  rules. The values stay where they were saved (`planner.gains_tax_pct`, `planner.dividend_tax_pct`,
  `portfolio.tax_base`; new `planner.losses`), so nothing saved is lost and `settings.json` needs no migration. **Reset
  section** of Tax returns these; that of Planner or Portfolio leaves them.
- **The Planner reads the rules from Settings** at each run (`FromSettings`, ADR 0138) and its result says which were
  used. A plan taxed once at the end has no years, and does not change.
- **Withdrawals** sell a month at a time and have no year to close: a month's loss is kept for the months after it.
  With `carry` off that loss is dropped at each new year, with `set_off` off before every sale (`withdraw.forgotten`),
  and the result says so. A month's own sales stay one net gain, also with `set_off` off: the lots are sold as one. The
  years are the entered plan's, on a window of history too. A plan handed over inside a year brings that year's unused
  loss with it even when none is carried on, since the year is not over. The other three switches touch dividends and
  years, which the monthly engine does not have.
- **The tax shield** of a plan taxed every year is worth the loss left to carry: with none carried it adds nothing, and
  the result says that instead.
- **An issuer, not a listing.** `app.data.issuers.Issuer` is a kind (share or fund) and a country (IL, US, other). The
  universe suggests it by currency and type; a dollar ticker whose `.TA` twin is known under a like name is
  Israeli. (From RM8 a fund that only the list of fees knows, as VOO or CSPX.L, is foreign: ADR 0238.) The Planner
  uses the suggestion and says so: it does not read the ledger's table, which is the user's own. (From RM1 a plan
  run on its page takes the user's word too: ADR 0218.) The user's
  word on a security is kept in `ledger_securities` (schema version 10); until then the row is **Not checked** and the
  suggestion counts. The table lists every security ever traded, since one sold whole stands behind an earlier year.
- **A dividend's Israeli tax** is what was withheld when it was paid in shekels or by an Israeli issuer; otherwise the
  withholding is foreign, and Israel's part is the rate less it.
- **The rebalancing plan** still sees each sale alone; with `set_off` off, only its gains are taxed.

## How it is checked
- `test_settle_by_source.py`: by the law, `settle` equals the least tax over every legal split of the losses (brute
  force); no shekel of loss is used twice or lost; Lenient equals the old function; an all-Israeli year is as before;
  the rules are ordered (law ≤ strict ≤ none).
- The Planner's golden model settles by source in its own code, one loss at a time through its pockets, under the four
  sets of rules, for the three bases, rebalanced or not.
- `app-v9.db` migrates to version 10 with every row kept.

## Not done, and said on screen
- The foreign tax credit above Israel's tax, kept five years (section 205A); the surtax; a substantial shareholder's
  rate; a bank's own set-off, which may count a fund's payouts.
- First in, first out stays `verified=False`: no current official text was found.
- When a sale made to use a loss is improper (circular, 5) is RM2's.
- Interest: the ledger's interest rows are not in the set-off.

## Sources
- Income Tax Circular 10/2025, 3.3, 3.7, 3.8, 4.1 to 4.3, 5, 6.1 to 6.3:
  [PDF](https://www.gov.il/BlobFolder/policy/professional-directives-271125-1/he/IncomeTax_professional-directives-271125-1.pdf)
- The Income Tax Ordinance, sections 89, 92, 125B1, 205A:
  [PDF](https://www.btl.gov.il/Laws1/02_0103_000000.pdf) (the National Insurance Institute's copy)
