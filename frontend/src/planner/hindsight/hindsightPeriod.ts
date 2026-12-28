import type { HindsightPeriod } from '../../api/hindsight.ts';
import { formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import { percent } from '../plannerFormat.ts';

/** What the Hindsight tab says of other periods (MX6): the words and the rows, with no layout. */

/** What the map is painted by. */
export type Paint = 'gap' | 'real';

/** How many times an equal split the best route left. */
export const timesEven = ({ route, even }: HindsightPeriod) =>
  even.final > 0 ? route.final / even.final : null;

export const timesText = (value: number | null) =>
  value === null ? '—' : `${format(value, 'number')}×`;

/** From where a cell gets the next stronger tint, up and down from what is even (1 and 0). */
const STEPS: Record<Paint, readonly number[]> = { gap: [1.25, 2, 4], real: [0.1, 0.25, 0.5] };

/** How strongly a cell is painted, 0 to 3, and whether for more or for less; null: it is even. */
export function strength(
  period: HindsightPeriod,
  paint: Paint,
): { up: boolean; step: number } | null {
  const value = paint === 'gap' ? timesEven(period) : period.route.yearly_real;
  if (value === null) return null;
  const even = paint === 'gap' ? 1 : 0;
  // What shows as even has no colour.
  if (Math.abs(value - even) < 0.005) return null;
  const up = value > even;
  // A half is as far below as twice is above.
  const size = up ? value : paint === 'gap' ? 1 / Math.max(value, 1e-9) : -value;
  return { up, step: STEPS[paint].filter((s) => size >= s).length };
}

export interface MapRow {
  start: string;
  shift: number;
  /** By the map's lengths; undefined: no prices for it. */
  cells: (HindsightPeriod | undefined)[];
}

/** The map: its lengths in years, and a row a start. */
export function mapRows(periods: readonly HindsightPeriod[]): { years: number[]; rows: MapRow[] } {
  const years = [...new Set(periods.map((p) => p.years ?? 0))].sort((a, b) => a - b);
  const starts = [...new Set(periods.map((p) => p.shift))].sort((a, b) => a - b);
  return {
    years,
    rows: starts.map((shift) => {
      const own = periods.filter((p) => p.shift === shift);
      return {
        start: own[0]?.start ?? '',
        shift,
        cells: years.map((y) => own.find((p) => p.years === y)),
      };
    }),
  };
}

export interface Spread {
  name: string;
  worst: string;
  middle: string;
  best: string;
  /** The run's own period; '—' when it is none of the starts. */
  own: string;
  /** The share of the other starts that left less; null: no other. */
  below: number | null;
}

const NUMBERS: readonly [string, (p: HindsightPeriod) => number | null, (v: number) => string][] = [
  ['Best route, a year, real', (p) => p.route.yearly_real, percent],
  ['Equal split, a year, real', (p) => p.even.yearly_real, percent],
  ['Times an equal split', timesEven, timesText],
];

/** How the starts are spread: the worst, the middle and the best of each number, with its day. */
export const spread = (periods: readonly HindsightPeriod[]): Spread[] =>
  NUMBERS.flatMap(([name, of, text]) => {
    const known = periods
      .flatMap((p) => {
        const value = of(p);
        return value === null ? [] : [{ p, value }];
      })
      .sort((a, b) => a.value - b.value);
    const [worst, best] = [known[0], known.at(-1)];
    if (worst === undefined || best === undefined) return [];
    const half = (known.length - 1) / 2;
    const at = (k: number) => known[k]?.value ?? 0;
    const dated = ({ p, value }: (typeof known)[number]) =>
      `${text(value)} (${formatDay(p.start)})`;
    const own = known.find(({ p }) => p.shift === 0);
    const others = known.filter(({ p }) => p.shift !== 0);
    return [
      {
        name,
        worst: dated(worst),
        middle: text((at(Math.floor(half)) + at(Math.ceil(half))) / 2),
        best: dated(best),
        own: own === undefined ? '—' : text(own.value),
        below:
          own === undefined || others.length === 0
            ? null
            : others.filter(({ value }) => value < own.value).length / others.length,
      },
    ];
  });

/** A period as the file has it: every number as the run gave it. */
export const periodRow = (p: HindsightPeriod) => ({
  start: p.start,
  end: p.end,
  years: p.years,
  stocks_trading: p.trading,
  final: p.route.final,
  yearly: p.route.yearly,
  yearly_real: p.route.yearly_real,
  equal_split_final: p.even.final,
  equal_split_yearly: p.even.yearly,
  equal_split_yearly_real: p.even.yearly_real,
  times_equal_split: timesEven(p),
});
export const PERIOD_FIELDS = [
  'start',
  'end',
  'years',
  'stocks_trading',
  'final',
  'yearly',
  'yearly_real',
  'equal_split_final',
  'equal_split_yearly',
  'equal_split_yearly_real',
  'times_equal_split',
] as const;
