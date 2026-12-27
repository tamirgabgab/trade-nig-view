import type { HindsightAction, HindsightLine } from '../../api/hindsight.ts';
import type { Colours } from '../../store/hindsightStore.ts';
import { dayOf } from '../plannerCharts.ts';

/** The geometry and the words of the Hindsight graph (MX3b), with no layout. */

/** Cash, as the run names it (a ticker is upper case). */
export const CASH = 'Cash';

/** A name's colour in CSS: its own, or the grey that cash and the names past the twelfth share. */
export function paintOf(colours: Colours, name: string): string {
  const colour = name === CASH ? undefined : colours[name];
  if (colour === undefined) return 'var(--color-text-muted)';
  return colour.startsWith('#') ? colour : `var(--color-series-${colour})`;
}

/** What the line is: the money if all of it were sold that day; the same in the first day's
 *  shekels; or what was held, before the sale's costs and tax. */
export type Money = 'net' | 'real' | 'held';

interface Part {
  name: string;
  values: number[];
  under: number[];
}

export interface Painted {
  days: number[];
  total: number[];
  /** Each holding's share of the line by its value, and the shares before it, which it stands on:
   *  they add up to the line on every day. */
  parts: Part[];
  /** Everything put in so far. */
  put: number[];
  /** What stands beside it, net as it is; none beside what was held before a sale. */
  even: number[] | null;
  without: number[] | null;
  index: number[] | null;
}

export function painted(line: HindsightLine, money: Money): Painted {
  const over = (values: readonly number[]) =>
    money === 'real' ? values.map((v, i) => v / (line.level[i] ?? 1)) : [...values];
  const held = line.net.map((_, i) =>
    line.holdings.reduce((sum, h) => sum + (h.values[i] ?? 0), 0),
  );
  const total = money === 'held' ? held : over(line.net);
  let put = 0;
  let under = total.map(() => 0);
  return {
    days: line.dates.map(dayOf),
    total,
    parts: line.holdings.map((h) => {
      const values = h.values.map((v, i) => (v > 0 ? ((total[i] ?? 0) * v) / (held[i] ?? v) : 0));
      const part = { name: h.name, values, under };
      under = under.map((v, i) => v + (values[i] ?? 0));
      return part;
    }),
    // Each deposit over the index of its own day.
    put: line.put.map((v, i) => {
      put += (v - (line.put[i - 1] ?? 0)) / (money === 'real' ? (line.level[i] ?? 1) : 1);
      return put;
    }),
    even: money === 'held' ? null : over(line.even),
    without: money === 'held' || line.without === null ? null : over(line.without),
    index: money === 'held' || line.index === null ? null : over(line.index),
  };
}

/** Half of the time under this share of the top, a linear axis shows little of the way there. */
const LOW = 0.25;

/** Whether Auto draws a log scale: the money spends half of the days in the lowest quarter. */
export function autoLog(total: readonly number[]): boolean {
  const sorted = [...total].sort((a, b) => a - b);
  return (sorted[Math.floor((sorted.length - 1) / 2)] ?? 0) < LOW * (sorted.at(-1) ?? 0);
}

/** Unbroken days of one holding. */
export interface Run {
  part: Part;
  /** Its first and last index. */
  from: number;
  to: number;
}

/** The runs in which a holding is worth something, a day more on each side, where its area closes. */
export function runsOf(part: Part): Run[] {
  const { values } = part;
  const runs: Run[] = [];
  values.forEach((v, i) => {
    if (v <= 0) return;
    const last = runs.at(-1);
    if (last !== undefined && last.to >= i) last.to = Math.min(i + 1, values.length - 1);
    else runs.push({ part, from: Math.max(i - 1, 0), to: Math.min(i + 1, values.length - 1) });
  });
  return runs;
}

/** The runs of the largest holding of each day, until the day the next one is. */
export function largestOf(parts: readonly Part[], length: number): Run[] {
  const runs: Run[] = [];
  for (let i = 0; i < length; i += 1) {
    let top: Part | undefined;
    for (const part of parts) {
      if ((part.values[i] ?? 0) > (top?.values[i] ?? 0)) top = part;
    }
    const last = runs.at(-1);
    if (last !== undefined) last.to = i;
    if (top !== undefined && top !== last?.part) runs.push({ part: top, from: i, to: i });
  }
  return runs;
}

/** A day on which something was done, and what, in words. */
export interface Deed {
  date: string;
  deposit: boolean;
  trade: boolean;
  text: string;
}

export function deedsOf(actions: readonly HindsightAction[], money: (v: number) => string): Deed[] {
  const days = new Map<string, HindsightAction[]>();
  for (const a of actions) {
    if (a.kind === 'kept' || a.kind === 'stayed') continue;
    days.set(a.date, [...(days.get(a.date) ?? []), a]);
  }
  const say = (a: HindsightAction) => {
    if (a.kind === 'deposit') return `Deposit ${money(a.amount ?? 0)}`;
    if (a.kind === 'to_cash') return 'To cash';
    if (a.kind === 'from_cash') return 'From cash';
    return `${a.kind === 'buy' ? 'Buy' : 'Sell'} ${a.symbols.join(', ')}`;
  };
  return [...days].map(([date, rows]) => ({
    date,
    deposit: rows.some((a) => a.kind === 'deposit'),
    trade: rows.some((a) => a.kind === 'buy' || a.kind === 'sell'),
    text: [...new Set(rows.map(say))].join(', '),
  }));
}
