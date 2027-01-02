/**
 * The portfolio's tables as files (DP1), by the rules of `csvTables.ts`: each as it is on screen,
 * with the API's field names, every number at full precision, a day as it is and a missing value
 * empty. A share or a return is a fraction unless its name ends in `_pct`.
 */
import type {
  LedgerAllocation,
  LedgerAward,
  LedgerDimension,
  LedgerHoldings,
  LedgerIncome,
  LedgerSales,
  LedgerTransaction,
} from '../api/ledger.ts';
import { fields, type CsvCell, type CsvTable } from '../components/csv.ts';
import type { HoldingColumn } from '../store/portfolioSettings.ts';
import type { HoldingRow } from './holdingRows.tsx';
import { dayPercent } from './ledgerView.ts';

type AccountOf = (id: number) => string;

const HOLDING: Readonly<
  Record<HoldingColumn, readonly (readonly [string, (r: HoldingRow) => CsvCell])[]>
> = {
  units: [['units', (r) => r.units]],
  price: [['price', (r) => r.price]],
  day: [
    ['day_ils', (r) => r.day?.amount ?? null],
    ['day_pct', (r) => (r.day === null ? null : dayPercent(r.day))],
  ],
  value: [['value_ils', (r) => r.value]],
  weight: [['weight_pct', (r) => r.weight]],
  gain: [['gain_ils', (r) => r.gain]],
  gain_pct: [['gain_pct', (r) => r.gain_pct]],
  average_cost: [['average_cost', (r) => r.average_cost]],
  cost: [['cost', (r) => r.cost]],
  average_cost_ils: [['average_cost_ils', (r) => r.average_cost_ils]],
  cost_ils: [['cost_ils', (r) => r.cost_ils]],
  lots: [['lots', (r) => r.lots]],
  tax: [['tax_if_sold_ils', (r) => r.tax]],
};

/** The rows and the columns shown, in their order; `currency` is the price's and the cost's. */
export function holdingsTable(
  rows: readonly HoldingRow[],
  columns: readonly HoldingColumn[],
  accountOf: AccountOf,
): CsvTable {
  const shown = columns.flatMap((c) => HOLDING[c]);
  return {
    headers: ['symbol', 'account', 'currency', ...shown.map(([name]) => name)],
    rows: rows.map((r) => [
      r.symbol,
      accountOf(r.account_id),
      r.currency,
      ...shown.map(([, of]) => of(r)),
    ]),
  };
}

const TRANSACTION = [
  'day',
  'account',
  'kind',
  'symbol',
  'units',
  'ratio',
  'price',
  'amount',
  'currency',
  'to_amount',
  'to_currency',
  'fee',
  'tax',
  'note',
] as const;

export const transactionsTable = (
  rows: readonly LedgerTransaction[],
  accountOf: AccountOf,
): CsvTable =>
  fields(
    rows.map((t) => ({ ...t, account: accountOf(t.account_id) })),
    TRANSACTION,
  );

export const allocationTable = (
  rows: readonly LedgerAllocation['dimensions'][string][number][],
  dimension: LedgerDimension,
): CsvTable => ({
  headers: [dimension, 'value_ils', 'weight', 'target', 'drift', 'drift_value_ils'],
  rows: rows.map((g) => [g.name, g.value, g.weight, g.target, g.drift, g.drift_value]),
});

export const cashTable = (
  cash: readonly LedgerHoldings['cash'][number][],
  balances: readonly LedgerHoldings['balances'][number][],
  accountOf: AccountOf,
): CsvTable => ({
  headers: ['account', 'what', 'day', 'amount', 'currency'],
  rows: [
    ...cash.map((c) => [accountOf(c.account_id), 'cash', null, c.amount, c.currency]),
    ...balances.map((b) => [accountOf(b.account_id), 'balance', b.day, b.amount, b.currency]),
  ],
});

export const awardsTable = (awards: readonly LedgerAward[]): CsvTable => ({
  headers: [
    'symbol',
    'kind',
    'day',
    'units',
    'sold',
    'held',
    'value_ils',
    'unvested',
    'unvested_value_ils',
    'next_vest_units',
    'next_vest_day',
    'capital_from',
  ],
  rows: awards.map((a) => [
    a.symbol,
    a.kind,
    a.day,
    a.units,
    a.sold,
    a.held,
    a.value,
    a.unvested,
    a.unvested_value,
    a.next_vest?.units ?? null,
    a.next_vest?.day ?? null,
    a.capital_from,
  ]),
});

/** Newest first, as on screen; every column, also one the screen leaves out while it is all 0. */
export const taxYearsTable = (years: LedgerIncome['years']): CsvTable =>
  fields(years.toReversed(), [
    'year',
    'gains',
    'losses',
    'at_risk',
    'more_without',
    'net',
    'carried_in',
    'against_dividends',
    'refund',
    'taxable',
    'tax',
    'surtax',
    'owed',
    'carried_out',
    'foreign_left',
    'foreign_left_until',
    'tax_paid',
    'advance_paid',
    'left_to_pay',
    'unknown',
  ]);

/** By month, newest first: a year's are its months' sums. */
export const dividendsTable = (months: LedgerIncome['months']): CsvTable =>
  fields(months.toReversed(), [
    'month',
    'gross',
    'withheld',
    'net',
    'interest',
    'interest_withheld',
  ]);

export const expectedTable = (expected: LedgerIncome['expected']): CsvTable =>
  fields(expected, [
    'day',
    'pay_date',
    'symbol',
    'per_share',
    'units',
    'amount',
    'currency',
    'amount_ils',
  ]);

/** A sale a row, its two-row header flat: `into_3m` is what its money made three months on less
 *  what the symbol sold made, as a fraction; `index_3m` the index's. */
export function salesTable(
  sales: LedgerSales['sales'],
  currency: string,
  accountOf: AccountOf,
  intoText: (s: LedgerSales['sales'][number]) => string,
): CsvTable {
  const sides = ['into', 'index'] as const;
  const months = sales[0]?.after.map((a) => a.months) ?? [];
  return {
    headers: [
      'symbol',
      'day',
      'account',
      'amount',
      'currency',
      'into',
      'back',
      'fee',
      'tax',
      'as_written',
      ...sides.flatMap((side) => months.map((m) => `${side}_${String(m)}m`)),
    ],
    rows: sales.map((s) => [
      s.symbol,
      s.day,
      accountOf(s.account_id),
      s.amount,
      currency,
      intoText(s),
      s.back,
      s.fee,
      s.tax,
      s.as_written,
      ...sides.flatMap((side) =>
        s.after.map((a) => {
          const other = a[side];
          return a.sold === null || other === null ? null : other - a.sold;
        }),
      ),
    ]),
  };
}
