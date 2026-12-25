import type { LedgerDecisions } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import type { WaterfallRow } from '../planner/plannerCharts.ts';

export type Way = NonNullable<LedgerDecisions['way']>;

/** Below half an agora a step is written 0.00: it moved nothing. */
const NOTHING = 0.005;

/** The rows of the way (WV5): where the money stood, each step, the value, and past it what a sale
 *  of everything today would leave. */
export function wayRows(way: Way, start: string): WaterfallRow[] {
  const total = (label: string, value: number): WaterfallRow => ({
    label,
    amounts: [value],
    total: true,
  });
  const steps: [string, number | null | undefined][] = [
    [way.dollar === null ? 'Prices and the exchange rate' : 'Prices', way.prices],
    ['The dollar', way.dollar],
    ['Dividends, before tax', way.dividends],
    ['Interest, before tax', way.interest],
    ['Fees', way.fees],
    ['Tax paid', way.tax],
  ];
  const sale: [string, number | null | undefined][] = [
    ['Tax if all were sold today', way.sale_tax],
    ['Fees of that sale', way.sale_fees],
  ];
  const drawn = (rows: typeof steps): WaterfallRow[] =>
    rows.flatMap(([label, value]) =>
      value == null || Math.abs(value) < NOTHING
        ? []
        : [{ label, amounts: [value], tone: value > 0 ? 'gain' : 'loss' }],
    );
  const past = drawn(sale);
  return [
    ...(Math.abs(way.start) < NOTHING
      ? [total('Put in', way.put_in)]
      : [
          total(`Value before ${formatDay(start)}`, way.start),
          ...(Math.abs(way.put_in) < NOTHING ? [] : [{ label: 'Put in', amounts: [way.put_in] }]),
        ]),
    ...drawn(steps),
    total('Value', way.value),
    ...past,
    ...(past.length === 0
      ? []
      : [total('Left after that sale', way.value + (way.sale_tax ?? 0) + (way.sale_fees ?? 0))]),
  ];
}
