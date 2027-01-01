/** Where the tax page's own sums come from (TX2, ADR 0310): a part the backend takes apart is asked
 *  for, and the rest say their source. Each is computed from the parts it shows. */
import type { Address, Fact } from '../api/explain.ts';
import type { LedgerYearPage } from '../api/ledger.ts';

const part = (label: string, value: number, rest: Partial<Fact>): Fact => ({
  label,
  value,
  kind: 'money',
  currency: 'ILS',
  ...rest,
});
const less = (label: string, [first, ...rest]: [Fact, ...Fact[]]): Fact =>
  part(
    label,
    rest.reduce((s, p) => s - p.value, first.value),
    {
      how: 'difference',
      parts: [first, ...rest],
    },
  );

const LEDGER = { source: 'Tax rows of your ledger' };
const RULES: Partial<Fact> = {
  source: 'The rules of Settings > Tax',
  link: { to: 'settings', id: 'tax' },
};

export const dueOf = ({ year }: LedgerYearPage): Address => ({ number: 'year_tax', year });
export const bankOf = ({ year }: LedgerYearPage, account_id: number): Address => ({
  number: 'year_tax',
  year,
  account_id,
});
export const ownOf = ({ year }: LedgerYearPage): Address => ({ number: 'year_own', year });

const due = (page: LedgerYearPage) =>
  part(`The tax of ${String(page.year)}`, page.due, { ask: dueOf(page) });
const own = (page: LedgerYearPage) =>
  part('The tax of the accounts with none withheld', page.own.tax, { ask: ownOf(page) });

export const leftFact = (page: LedgerYearPage): Fact =>
  less('Left for you to pay', [
    own(page),
    part('Paid, in their tax rows', page.own.recorded, LEDGER),
    part('Paid with the half-year reports', page.own.advances, {
      source: 'Tax papers, as you marked them',
    }),
  ]);

export const betweenFact = (page: LedgerYearPage): Fact =>
  less('Only in a yearly return', [
    due(page),
    ...page.banks.map((b) =>
      part(`The tax in ${b.name} alone`, b.tax, { ask: bankOf(page, b.account_id) }),
    ),
    own(page),
  ]);

/** What selling the year-end list's holdings takes off. */
export const savingFact = (page: LedgerYearPage, saving: number): Fact =>
  less('Off this year’s tax', [
    due(page),
    part('The same with those sales', page.due - saving, { source: 'The year-end list' }),
  ]);

/** A loss less what the year used of it. */
export const unusedFact = (label: string, loss: Fact, unused: number): Fact =>
  less(label, [loss, part('Used this year', loss.value - unused, RULES)]);
export const lossesPart = (page: LedgerYearPage): Fact =>
  part('This year’s losses', -page.of.losses, {
    ask: { number: 'year_losses', year: page.year },
  });
export const carriedPart = (page: LedgerYearPage): Fact =>
  part('Loss carried into the year', page.of.carried_in, {
    source: 'Your ledger’s earlier years, and the loss you typed',
  });

export const freeFact = (gain: number): Fact =>
  part('A gain that adds no tax', gain, {
    ...RULES,
    how: 'rule',
    rule: 'The largest gain after which the year’s tax is as it is now: past it, a shekel is taxed, or takes a loss back from the dividends',
  });

export const surtaxFact = (
  { threshold, income, capital }: NonNullable<LedgerYearPage['surtax_room']>,
  since: number,
): Fact =>
  less('Left until the surtax', [
    part('The yearly threshold', threshold, { source: 'Section 121B of the Ordinance' }),
    part(`Your income besides the portfolio, typed for ${since}`, income, {
      source: 'Settings > Tax',
      link: { to: 'settings', id: 'tax' },
    }),
    part('The portfolio’s gains, dividends and interest this year', capital, RULES),
  ]);
