import type { Bar } from '../api/bars.ts';
import { addDays } from '../components/calendar.ts';
import { localDate } from '../components/formatClock.ts';
import type { LineSource } from './chartTypes.ts';
import { barSeconds } from './visibleRange.ts';

/**
 * Bars by their time, for what is kept as a time and shown on any chart (WV2, ADR 0260): the
 * cursors A and B, and an earlier period drawn over the chart. A time is a day ('YYYY-MM-DD') or an
 * instant (UTC seconds). A day is matched to a day, by the exchange's calendar: on the shared UTC
 * clock (`syncTime.ts`) a Tel Aviv day starts inside New York's day before.
 */
type Time = Bar['time'];

/** Where `bar` stands to `time`: negative before it, 0 on it, positive after it. */
function order(bar: Time, time: Time, zone: string): number {
  if (typeof bar === 'number' && typeof time === 'number') return bar - time;
  const [a, b] = [localDate(bar, zone), localDate(time, zone)];
  return a < b ? -1 : a > b ? 1 : 0;
}

/** The first bar on or after `time`; `bars.length` when there is none. */
export function firstFrom(bars: readonly Bar[], time: Time, zone: string): number {
  let [low, high] = [0, bars.length];
  while (low < high) {
    const mid = (low + high) >> 1;
    if (order(bars[mid]?.time ?? 0, time, zone) < 0) low = mid + 1;
    else high = mid;
  }
  return low;
}

/**
 * The bar that holds `time`, else the last one before it (a holiday, a night); null outside the
 * bars: before the first one, or past the end of the last one (`length` seconds after its start).
 * So a time after a replay's bar is on no bar.
 */
export function barHolding(
  bars: readonly Bar[],
  time: Time,
  length: number,
  zone: string,
): number | null {
  const i = firstFrom(bars, time, zone);
  const at = bars[i];
  if (at !== undefined) {
    if (order(at.time, time, zone) === 0) return i;
    return i > 0 ? i - 1 : null;
  }
  const last = bars.at(-1);
  if (last === undefined) return null;
  // A day after the last minute bar's is another session: only an instant can be inside that bar.
  if (typeof last.time === 'number' && typeof time === 'string') return null;
  const t = typeof last.time === 'string' ? localDate(time, zone) : time;
  return barSeconds(t) < barSeconds(last.time) + length ? i - 1 : null;
}

/** Earlier periods a chart draws over itself at most (the backend's MAX_PERIODS). */
export const MAX_PERIODS = 2;

/** An earlier period drawn over the chart. */
export interface Period {
  /** Its first bar: the first one on or after this time. */
  start: Time;
  /** Its last day; null: until the bar it is drawn from. */
  end: string | null;
  /** The bar of the chart its first bar is drawn on: the first one on or after this time. */
  over: Time;
}

/** A period on the chart's bars, as indexes: old bar `start + k` is drawn at bar `over + k`. */
export interface PeriodSpan {
  start: number;
  end: number;
  over: number;
}

/** A weekend with holidays round it, in seconds. */
const CLOSED = 10 * 86_400;

/**
 * Where `period` is in `bars`, or why it cannot be drawn. The bars are the chart's own (cut at a
 * replay's bar), so nothing after them is ever read. `older`: there are older ones, not loaded.
 */
export function periodSpan(
  bars: readonly Bar[],
  { start, end, over }: Period,
  length: number,
  zone: string,
  older: boolean,
): PeriodSpan | 'before' | 'after' | 'none' {
  const first = bars[0];
  const [a, b] = [firstFrom(bars, start, zone), firstFrom(bars, over, zone)];
  if (first === undefined || b >= bars.length) return 'after';
  // The history's first bar stands for a start a few days before it (a weekend, a month's bar), not
  // for one from years before a listing. With older bars to load it stands for its own time alone.
  if (order(first.time, start, zone) > 0) {
    const wait = barSeconds(localDate(first.time, zone)) - barSeconds(localDate(start, zone));
    if (older || wait > CLOSED + length) return 'before';
  }
  const until = end === null ? b : firstFrom(bars, addDays(end, 1), zone);
  if (a >= b || until <= a) return 'none';
  return { start: a, end: until - 1, over: b };
}

/** Older bars are not loaded for a period past this many: a year of minutes, five of 5-minute
 *  bars. */
const MOST_BARS = 100_000;

/** Whether the bars back to `start` are few enough to load, by how close the loaded ones stand: over
 *  a week at least, as within one session no night or weekend is counted. */
export function inReach(bars: readonly Bar[], start: Time): boolean {
  const [first, last] = [barSeconds(bars[0]?.time ?? 0), barSeconds(bars.at(-1)?.time ?? 0)];
  const loaded = Math.max(last - first, 7 * 86_400);
  return ((last - barSeconds(start)) * bars.length) / loaded <= MOST_BARS;
}

/** Bar `i`'s change since bar `base` (a fraction); null at or below a zero price. */
export function changeSince(
  bars: readonly Bar[],
  base: number,
  i: number,
  field: LineSource,
): number | null {
  const [from, to] = [bars[base]?.[field], bars[i]?.[field]];
  return from === undefined || to === undefined || from <= 0 ? null : to / from - 1;
}

/**
 * The old period in the chart's prices, from bar `over` on: its first bar at the chart's price
 * there, and each one after it as far from it, in percent, as it was then:
 * $\text{old}_k \cdot \text{chart}_{over} / \text{old}_0$. Empty at or below a zero price.
 */
export function periodValues(
  bars: readonly Bar[],
  { start, end, over }: PeriodSpan,
  field: LineSource,
): number[] {
  const base = bars[start]?.[field] ?? 0;
  const from = bars[over]?.[field] ?? 0;
  if (base <= 0 || from <= 0) return [];
  return bars.slice(start, end + 1).map((bar) => (bar[field] / base) * from);
}
