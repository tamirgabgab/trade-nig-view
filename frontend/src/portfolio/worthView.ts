import type {
  LedgerAsset,
  LedgerAssetIn,
  LedgerDayAmount,
  LedgerLoan,
  LedgerLoanIn,
  LedgerNetWorth,
} from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';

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
export const inkOf = (group: WorthGroup) => `var(--color-series-${String(GROUPS[group].colour)})`;

/** One typed kind of asset. */
export const ASSET_KINDS = ['real_estate', 'vehicle', 'lent', 'valuables', 'other'] as const;

/** Each part's value on day `i`. */
export const valueOn = (worth: LedgerNetWorth, group: WorthGroup, i: number) =>
  worth.parts.find((p) => p.group === group)?.values.at(i) ?? 0;

/** The net worth on day `i` (-1: the last). */
export const totalOn = (worth: LedgerNetWorth, i: number) =>
  worth.parts.reduce((sum, p) => sum + (p.values.at(i) ?? 0), 0);

/** Each part's band by day, one on the other: what is owned up from 0, what is owed down from it. */
export function bandsOf(parts: LedgerNetWorth['parts'], days: number) {
  const up = Array<number>(days).fill(0);
  const down = Array<number>(days).fill(0);
  return parts.map(({ group, values }) => {
    const from = Array<number>(days);
    const to = Array<number>(days);
    values.forEach((v, i) => {
      // A debt repaid stays on its side, at nothing.
      const side = v < 0 || group === 'mortgage' || group === 'loans' ? down : up;
      from[i] = side[i] ?? 0;
      to[i] = (side[i] ?? 0) + v;
      side[i] = to[i];
    });
    return { group, from, to };
  });
}

/** The last day of the year before the last day's, or the first day there is. */
export function yearStart(days: readonly string[]): number {
  const year = (days.at(-1) ?? '').slice(0, 4);
  return Math.max(
    days.findLastIndex((d) => d < `${year}-01-01`),
    0,
  );
}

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
