import type {
  LedgerAsset,
  LedgerAssetIn,
  LedgerDayAmount,
  LedgerLoan,
  LedgerLoanIn,
  LedgerNetWorth,
} from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import type { StackPart } from './stack.ts';

export type WorthGroup = LedgerNetWorth['parts'][number]['group'];

/** What each part is called; its colour is `--color-series-N`, one for all its days. */
export const GROUPS: Record<WorthGroup, { name: string; colour: number }> = {
  portfolio: { name: 'Portfolio', colour: 1 },
  apartment: { name: 'Apartment', colour: 2 },
  real_estate: { name: 'Real estate', colour: 4 },
  vehicle: { name: 'Vehicles', colour: 7 },
  lent: { name: 'Money lent', colour: 5 },
  valuables: { name: 'Gold and valuables', colour: 11 },
  other: { name: 'Other assets', colour: 10 },
  mortgage: { name: 'Mortgage', colour: 6 },
  loans: { name: 'Loans', colour: 8 },
};

/** One typed kind of asset. */
export const ASSET_KINDS = ['real_estate', 'vehicle', 'lent', 'valuables', 'other'] as const;

/** Each part's value on day `i`. */
export const valueOn = (worth: LedgerNetWorth, group: WorthGroup, i: number) =>
  worth.parts.find((p) => p.group === group)?.values.at(i) ?? 0;

/** The net worth on day `i` (-1: the last). */
export const totalOn = (worth: LedgerNetWorth, i: number) =>
  worth.parts.reduce((sum, p) => sum + (p.values.at(i) ?? 0), 0);

/** The parts for the chart, what is owed on its own side of 0. */
export const partsOf = (worth: LedgerNetWorth): StackPart[] =>
  worth.parts.map(({ group, values }) => ({
    name: GROUPS[group].name,
    ink: `var(--color-series-${String(GROUPS[group].colour)})`,
    values,
    owed: group === 'mortgage' || group === 'loans',
  }));

/** An asset as it is saved, to put it back after a delete. */
export const assetIn = ({
  name,
  kind,
  currency,
  pace_pct,
  values,
}: LedgerAsset): LedgerAssetIn => ({ name, kind, currency, pace_pct, values });

export const loanIn = ({
  name,
  day,
  amount,
  months,
  rate_kind,
  rate_pct,
  linked,
  reset_years,
  repayment,
  balances,
}: LedgerLoan): LedgerLoanIn => ({
  name,
  day,
  amount,
  months,
  rate_kind,
  rate_pct,
  linked,
  reset_years,
  repayment,
  balances: balances ?? [],
});

/** An amount being typed on a day. */
export interface AmountRow {
  day: string;
  amount: string;
}

/** The rows as typed, the newest first. */
export const rowsOf = (amounts: readonly LedgerDayAmount[]): AmountRow[] =>
  amounts.map(({ day, amount }) => ({ day, amount: String(amount) })).reverse();

export const amountsOf = (rows: readonly AmountRow[]): LedgerDayAmount[] =>
  rows.map(({ day, amount }) => ({ day, amount: Number(amount) }));

/** Why the rows cannot be saved; null: they can. */
export function rowsProblem(rows: readonly AmountRow[], since = ''): string | null {
  if (rows.some((r) => r.day === '' || r.amount.trim() === '' || !(Number(r.amount) >= 0)))
    return 'Each row needs a day and an amount, 0 or more';
  if (new Set(rows.map((r) => r.day)).size < rows.length) return 'Two amounts on one day: keep one';
  const early = rows.find((r) => r.day < since);
  return early === undefined ? null : `${formatDay(early.day)} is before the loan was taken`;
}
