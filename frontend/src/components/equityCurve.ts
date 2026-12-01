import type { MonthRow } from '../api/backtest.ts';
import { extent } from './plotScale.ts';

/** Pure parts of the backtest results panel (B2): the drawdown, the points worth drawing, and the
 * monthly heat map's grid. */

/** Each bar's drawdown: its equity over the highest equity so far (the capital a peak too, as the
 * metrics count it, B3), minus one (0 at a new high). */
export function drawdown(equity: readonly number[], capital: number): number[] {
  let peak = capital;
  return equity.map((e) => {
    peak = Math.max(peak, e);
    return peak > 0 ? e / peak - 1 : 0;
  });
}

/** The lowest of `values` (a loop: a spread of 100,000 bars would overflow the call stack). */
export function lowest(values: readonly number[]): number {
  let low = Infinity;
  for (const v of values) low = Math.min(low, v);
  return low;
}

export function highest(values: readonly number[]): number {
  let high = -Infinity;
  for (const v of values) high = Math.max(high, v);
  return high;
}

/**
 * The indexes of `values` worth drawing `columns` pixels wide: all of them when they fit, else the
 * lowest and the highest of each column in their order (and the first and the last), so a line
 * through them keeps every spike.
 */
export function decimate(values: readonly number[], columns: number): number[] {
  const n = values.length;
  if (n <= 2 * columns) return Array.from({ length: n }, (_, i) => i);
  const out = [0];
  for (let c = 0; c < columns; c += 1) {
    const from = Math.floor((c * n) / columns);
    const to = Math.floor(((c + 1) * n) / columns);
    let lo = from;
    let hi = from;
    for (let i = from + 1; i < to; i += 1) {
      const v = values[i] ?? 0;
      if (v < (values[lo] ?? 0)) lo = i;
      if (v > (values[hi] ?? 0)) hi = i;
    }
    for (const i of lo === hi ? [lo] : [Math.min(lo, hi), Math.max(lo, hi)]) {
      if (i !== out.at(-1)) out.push(i);
    }
  }
  if (out.at(-1) !== n - 1) out.push(n - 1);
  return out;
}

export interface YearOfMonths {
  year: number;
  /** January to December; null where the run has no bar. */
  months: (MonthRow | null)[];
  /** The months compounded (the year's return); null after a ruin. */
  total: number | null;
}

/** The heat map's rows: one a year, oldest first. */
export function monthGrid(rows: readonly MonthRow[]): YearOfMonths[] {
  const years = new Map<number, YearOfMonths>();
  for (const row of rows) {
    let year = years.get(row.year);
    if (year === undefined) {
      year = { year: row.year, months: new Array<MonthRow | null>(12).fill(null), total: 1 };
      years.set(row.year, year);
    }
    year.months[row.month - 1] = row;
    year.total =
      year.total === null || row.strategy === null ? null : year.total * (1 + row.strategy);
  }
  return [...years.values()]
    .sort((a, b) => a.year - b.year)
    .map((y) => ({ ...y, total: y.total === null ? null : y.total - 1 }));
}

/** A cell's tone and its strength (0 to 1, full at `full`, a 10 % month by default). */
export function shade(
  value: number | null,
  full = 0.1,
): { tone: 'up' | 'down' | 'none'; strength: number } {
  if (value === null || value === 0) return { tone: 'none', strength: 0 };
  return { tone: value > 0 ? 'up' : 'down', strength: Math.min(Math.abs(value) / full, 1) };
}

/**
 * Whether the equity reads better on a log scale (Auto): both curves positive and, on the linear
 * axis the chart would draw, the strategy's own range filling less than a quarter of its height
 * (a flat strategy beside a buy-and-hold that rose many times over).
 */
export function autoLog(equity: readonly number[], held: readonly number[]): boolean {
  if (equity.length === 0) return false;
  const low = Math.min(lowest(equity), lowest(held));
  const high = Math.max(highest(equity), highest(held));
  if (!(low > 0)) return false;
  const [lo, hi] = extent([low, high], 0.04);
  return hi > lo && (highest(equity) - lowest(equity)) / (hi - lo) < 0.25;
}
