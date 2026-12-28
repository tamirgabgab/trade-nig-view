import type { HindsightResult, HindsightRow, HindsightSide } from '../../api/hindsight.ts';
import { formatDay } from '../../components/calendar.ts';
import { MONTHS } from '../../components/dateSettings.ts';
import { format } from '../../components/formatNumber.ts';
import type { WaterfallRow } from '../plannerCharts.ts';
import { answerName } from './hindsightRows.ts';

/** What the Hindsight tab's comparisons say (MX5): the words and the rows, with no layout. */

const RUNGS: Record<string, string> = {
  equal: 'Equal split',
  one_stock: 'The one best stock',
  each_deposit: 'The best stock for each deposit',
  switches: 'Switching on your calendar',
};
const INPUTS: Record<string, string> = {
  deposit_fee: 'The deposit fee',
  commissions: 'Commissions',
  management: 'The management fee',
  monthly: 'The account fee',
  conversion: 'Currency conversion',
  whole_shares: 'Whole shares only',
  surtax: 'The surtax',
  taxes: 'Tax',
  split: 'The split between stocks',
  switches: 'The most switches',
  stocks: 'The most stocks',
  standing: 'The standing order',
  invested: 'Always invested',
  holding: 'The holding times',
  all_costs: 'Every cost and tax',
  dollar: 'The dollar’s moves',
};

/** A number of months between two things, in words: `0` is once. */
export const every = (months: string) =>
  ({
    '0': 'Once, on the first day',
    '1': 'Every month',
    '3': 'Every quarter',
    '6': 'Every half year',
    '12': 'Every year',
    '24': 'Every 2 years',
  })[months] ?? `Every ${months} months`;

export const monthOf = (row: HindsightRow) =>
  row.month === null ? '—' : (MONTHS[row.month - 1] ?? '—');

export interface Rung {
  name: string;
  side: HindsightSide;
  /** What this rung left above the one before it; null: the first, and what is not a rung. */
  added: number | null;
}

/** The rungs, each with what it added, then the run's own plan and the S&P 500, which are none. */
export function rungs(rows: readonly HindsightRow[], result: HindsightResult): Rung[] {
  return [
    ...rows.map((r, k) => {
      const before = rows[k - 1];
      return {
        name: RUNGS[r.key] ?? r.key,
        side: r.side,
        added: before === undefined ? null : r.side.final - before.side.final,
      };
    }),
    {
      name: `Your plan: ${answerName(result).toLowerCase()}`,
      side: result.route,
      added: null,
    },
    ...(result.index === null ? [] : [{ name: 'S&P 500', side: result.index, added: null }]),
  ];
}

/** The way up the ladder: the equal split, what each thing known added, and where it ends. */
export function ladderRows(ladder: readonly Rung[]): WaterfallRow[] {
  const steps = ladder.filter((r) => r.added !== null);
  const first = ladder[0];
  const last = steps.at(-1);
  if (first === undefined || last === undefined) return [];
  return [
    { label: first.name, amounts: [first.side.final], total: true },
    ...steps.map(({ name, added }) => ({
      label: name,
      amounts: [added ?? 0],
      tone: (added ?? 0) < 0 ? ('loss' as const) : ('gain' as const),
    })),
    { label: 'With all of it known', amounts: [last.side.final], total: true },
  ];
}

export interface Often {
  /** The months between two decisions. */
  key: string;
  /** By the final sum, the best first. */
  months: HindsightRow[];
  best: HindsightRow;
  middle: number;
  worst: HindsightRow;
  /** The most when nothing is ever sold. */
  held: number | null;
}

/** A row a rhythm: its best, middle and worst month, and the best one with nothing ever sold. */
export function often(rows: readonly HindsightRow[]): Often[] {
  const most = (key: string, switches: boolean) =>
    rows
      .filter((r) => r.key === key && r.switches === switches)
      .sort((a, b) => b.side.final - a.side.final);
  return [...new Set(rows.map((r) => r.key))].flatMap((key) => {
    const months = most(key, true);
    const best = months[0];
    const worst = months.at(-1);
    if (best === undefined || worst === undefined) return [];
    const half = (months.length - 1) / 2;
    const at = (k: number) => months[k]?.side.final ?? 0;
    return [
      {
        key,
        months,
        best,
        middle: (at(Math.floor(half)) + at(Math.ceil(half))) / 2,
        worst,
        held: most(key, false)[0]?.side.final ?? null,
      },
    ];
  });
}

/** Each month of one rhythm, by the calendar. */
export const monthRows = ({ months }: Often): WaterfallRow[] =>
  [...months]
    .sort((a, b) => (a.month ?? 0) - (b.month ?? 0))
    .map((r) => ({ label: monthOf(r), amounts: [r.side.final], total: true }));

export interface Cost {
  name: string;
  side: HindsightSide;
  /** What the plan would leave more without it. */
  more: number;
  changed: boolean;
}

/** The plan without each input it has, by what the input takes; the plan itself is not a row. */
export function costs(rows: readonly HindsightRow[]): Cost[] {
  const own = rows.find((r) => r.key === 'plan')?.side.final ?? 0;
  return rows
    .filter((r) => r.key !== 'plan')
    .map((r) => ({
      name: INPUTS[r.key] ?? r.key,
      side: r.side,
      more: r.side.final - own,
      changed: r.changed,
    }))
    .sort((a, b) => b.more - a.more);
}

const TIMES: Record<string, string> = {
  yours: 'As your plan has it',
  on_the_day: 'On your dates, bought on the day',
  each_best: 'Each on its best day until the next',
  one_best: 'All of it on the one best day',
};

export interface When {
  name: string;
  /** The day, or how many and from when to when. */
  on: string;
  side: HindsightSide;
  /** Than on the plan's own dates; null: those. */
  more: number | null;
}

/** When the money comes, the plan's own dates first. */
export const times = (rows: readonly HindsightRow[]): When[] =>
  rows.map(({ key, days = [], side }) => {
    const [first = '', last = ''] = [days[0], days.at(-1)];
    return {
      name: TIMES[key] ?? key,
      on:
        days.length > 1
          ? `${format(days.length, 'count')} days, ${formatDay(first)} to ${formatDay(last)}`
          : formatDay(first),
      side,
      more: key === 'yours' ? null : side.final - (rows[0]?.side.final ?? 0),
    };
  });

/** A row as the file has it: every number as the run gave it. */
export const compareRow = ({ key, month, switches, changed, side, days }: HindsightRow) => ({
  key,
  month,
  switches: switches ? 'yes' : 'no',
  changed: changed ? 'yes' : 'no',
  put_in: side.deposited,
  final: side.final,
  net_profit: side.profit,
  yearly: side.yearly,
  yearly_real: side.yearly_real,
  costs: side.costs,
  taxes: side.taxes,
  days: days?.join(' ') ?? '',
});
export const COMPARE_FIELDS = [
  'key',
  'month',
  'switches',
  'changed',
  'put_in',
  'final',
  'net_profit',
  'yearly',
  'yearly_real',
  'costs',
  'taxes',
  'days',
] as const;
