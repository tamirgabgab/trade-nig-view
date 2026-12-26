import type { ReactNode } from 'react';

import type { LedgerHolding, LedgerIfSold, LedgerOverview } from '../api/ledger.ts';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import type { HoldingColumn } from '../store/portfolioSettings.ts';
import { dayPercent, gainMoney, holdingId, money, unitPrice } from './ledgerView.ts';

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

/** The rows together: the real money (a Model's is not), or a Model's own when nothing else is
 *  shown. What does not add up (a price, a tax alone) is left out. */
export function holdingTotal(
  all: readonly HoldingRow[],
): Partial<Record<HoldingColumn, ReactNode>> {
  const real = all.filter((r) => !r.model);
  const rows = real.length > 0 ? real : all;
  const day = {
    amount: sum(rows.map((r) => r.day?.amount)),
    base: sum(rows.map((r) => r.day?.base)),
  };
  const gained = rows.filter((r) => r.gain !== null);
  const gain = sum(gained.map((r) => r.gain));
  const cost = sum(gained.map((r) => r.value)) - gain;
  return {
    day: dayCell(day),
    value: money(sum(rows.map((r) => r.value)), 'ILS'),
    weight: real.length > 0 && format(sum(rows.map((r) => r.weight)), 'percent'),
    gain: <Gain value={gain} text={gainMoney(gain, 'ILS')} />,
    gain_pct: percentCell(cost > 0 ? (100 * gain) / cost : null),
    cost_ils: money(
      rows.some((r) => r.cost_ils === null) ? null : sum(rows.map((r) => r.cost_ils)),
      'ILS',
    ),
  };
}

const percentCell = (v: number | null) => (
  <Gain value={v} text={format(v, 'percent', { signed: true })} />
);
const dayCell = (day: HoldingRow['day']) =>
  day === null ? (
    '—'
  ) : (
    <Gain
      value={day.amount}
      text={`${gainMoney(day.amount, 'ILS')} (${format(dayPercent(day), 'percent', { signed: true })})`}
    />
  );

/** A holding's cell of one of the table's columns. */
export function holdingCell(r: HoldingRow, column: HoldingColumn): ReactNode {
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
    case 'day':
      return dayCell(r.day);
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
