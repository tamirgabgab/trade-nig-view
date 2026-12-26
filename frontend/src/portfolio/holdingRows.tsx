import type { ReactNode } from 'react';

import type { LedgerHolding, LedgerIfSold, LedgerOverview } from '../api/ledger.ts';
import type { Address, ExplainNumber, Fact } from '../api/explain.ts';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { Explained } from '../explain/Explained.tsx';
import type { HoldingColumn } from '../store/portfolioSettings.ts';
import { DayCell } from './DayCell.tsx';
import { gainMoney, holdingId, money, unitPrice } from './ledgerView.ts';

/** A holding with its numbers of today; null: not known. */
export type HoldingRow = Omit<LedgerHolding, 'lots'> &
  Record<'price' | 'value' | 'weight' | 'gain' | 'gain_pct' | 'tax', number | null> & {
    account: string;
    lots: number;
    day: { amount: number; base: number } | null;
  };

/** The holdings with their numbers of today (`/api/ledger/overview`), as Holdings and a symbol's
 *  page (WV7) both show them. */
export function holdingRows(
  holdings: readonly LedgerHolding[],
  overview: LedgerOverview | undefined,
  accountOf: ((id: number) => string) | null,
  sold?: LedgerIfSold,
): HoldingRow[] {
  const now = new Map(overview?.holdings.map((r) => [holdingId(r), r]));
  const tax = new Map(sold?.holdings.map((r) => [holdingId(r), r.tax]));
  return holdings.map((h) => {
    const id = holdingId(h);
    const today = now.get(id);
    return {
      ...h,
      account: accountOf?.(h.account_id) ?? '',
      lots: h.lots.length,
      price: today?.price ?? null,
      day: today?.day ?? null,
      value: today?.value ?? null,
      weight: today?.weight_pct ?? null,
      gain: today?.gain ?? null,
      gain_pct: today?.gain_pct ?? null,
      tax: tax.get(id) ?? null,
    };
  });
}

const sum = (values: readonly (number | null | undefined)[]) =>
  values.reduce<number>((s, v) => s + (v ?? 0), 0);

type Row = Pick<HoldingRow, 'account_id' | 'symbol'> & { account?: string };
const addressOf = (r: Row, number: ExplainNumber): Address => ({
  number,
  account_id: r.account_id,
  symbol: r.symbol,
});

/** The sum of `rows`' own numbers, each opening what makes it (WV8). */
export function sumFact<R extends Row>(
  label: string,
  number: ExplainNumber,
  rows: readonly R[],
  valueOf: (r: R) => number | null | undefined,
): Fact {
  const parts = rows.flatMap((r): Fact[] => {
    const value = valueOf(r);
    if (value == null) return [];
    const name = r.account ? `${r.symbol}, ${r.account}` : r.symbol;
    return [{ ...ILS, label: name, value, ask: addressOf(r, number) }];
  });
  return { ...ILS, label, value: sum(parts.map((p) => p.value)), how: 'sum', parts };
}
const ILS = { kind: 'money', currency: 'ILS' } as const;

/** `part` as a percent of `whole`. */
const percentFact = (part: Fact, whole: Fact): Fact => ({
  label: `${part.label}, percent`,
  value: (100 * part.value) / whole.value,
  kind: 'percent',
  how: 'percent',
  parts: [part, whole],
  signed: true,
});

/** `rows`' last session together, as `DayCell` shows it. */
export function dayFacts(
  label: string,
  rows: readonly (Row & { day: { amount: number; base: number } | null })[],
) {
  const of: Fact = { ...sumFact(label, 'day', rows, (r) => r.day?.amount), signed: true };
  const base: Fact = {
    ...ILS,
    label: 'What it is a percent of',
    value: sum(rows.map((r) => r.day?.base)),
    source: 'Each at its close before the last session, and what was bought in it',
  };
  return { day: { amount: of.value, base: base.value }, of, percent: percentFact(of, base) };
}

/** The rows together: the real money (a Model's is not), or a Model's own when nothing else is
 *  shown. What does not add up (a price, a tax alone) is left out. */
export function holdingTotal(
  all: readonly HoldingRow[],
): Partial<Record<HoldingColumn, ReactNode>> {
  const real = all.filter((r) => !r.model);
  const rows = real.length > 0 ? real : all;
  const gained = rows.filter((r) => r.gain !== null);
  const signed = { signed: true };
  const value = sumFact('Value', 'value', rows, (r) => r.value);
  const gain = { ...sumFact('Gain', 'gain', gained, (r) => r.gain), ...signed };
  const cost = sumFact('Cost', 'cost_ils', gained, (r) => (r.value ?? 0) - (r.gain ?? 0));
  const costs = sumFact('Cost', 'cost_ils', rows, (r) => r.cost_ils);
  const weights = sumFact('Weight', 'weight_pct', rows, (r) => r.weight);
  const weight: Fact = {
    ...weights,
    kind: 'percent',
    parts: weights.parts?.map((p) => ({ ...p, kind: 'percent' })) ?? [],
  };
  const percent = percentFact(gain, cost);
  return {
    day: <DayCell {...dayFacts('Day’s change', rows)} />,
    value: (
      <Explained of={value} value={value.value}>
        {money(value.value, 'ILS')}
      </Explained>
    ),
    weight: real.length > 0 && (
      <Explained of={weight} value={weight.value}>
        {format(weight.value, 'percent')}
      </Explained>
    ),
    gain: (
      <Explained of={gain} value={gain.value}>
        <Gain value={gain.value} text={gainMoney(gain.value, 'ILS')} />
      </Explained>
    ),
    gain_pct: (
      <Explained of={percent} value={cost.value > 0 ? percent.value : null}>
        {percentCell(cost.value > 0 ? percent.value : null)}
      </Explained>
    ),
    cost_ils: rows.some((r) => r.cost_ils === null) ? (
      money(null, 'ILS')
    ) : (
      <Explained of={costs} value={costs.value}>
        {money(costs.value, 'ILS')}
      </Explained>
    ),
  };
}

const percentCell = (v: number | null) => (
  <Gain value={v} text={format(v, 'percent', { signed: true })} />
);

/** A column's number, as `/explain` names it; the count of lots has none. */
const NUMBERS: Partial<Record<HoldingColumn, ExplainNumber>> = {
  units: 'units',
  price: 'price',
  average_cost: 'average_cost',
  cost: 'cost',
  cost_ils: 'cost_ils',
  value: 'value',
  weight: 'weight_pct',
  gain: 'gain',
  gain_pct: 'gain_pct',
  tax: 'tax',
};

/** A holding's cell of one of the table's columns, with where it comes from (WV8). */
export function holdingCell(r: HoldingRow, column: HoldingColumn): ReactNode {
  if (column === 'day') {
    return <DayCell day={r.day} of={addressOf(r, 'day')} percent={addressOf(r, 'day_pct')} />;
  }
  const number = NUMBERS[column];
  const text = cellText(r, column);
  if (number === undefined) return text;
  const value = column === 'lots' ? null : r[column];
  return (
    <Explained of={addressOf(r, number)} value={value}>
      {text}
    </Explained>
  );
}

function cellText(r: HoldingRow, column: Exclude<HoldingColumn, 'day'>): ReactNode {
  switch (column) {
    case 'units':
      return format(r.units, 'quantity');
    case 'lots':
      return format(r.lots, 'count', { yours: true });
    case 'price':
      return unitPrice(r.price, r.currency);
    case 'average_cost':
    case 'cost':
      return money(r[column], r.currency);
    case 'weight':
      return format(r.weight, 'percent');
    case 'gain':
      return <Gain value={r.gain} text={gainMoney(r.gain, 'ILS')} />;
    case 'gain_pct':
      return percentCell(r.gain_pct);
    default:
      return money(r[column], 'ILS');
  }
}
