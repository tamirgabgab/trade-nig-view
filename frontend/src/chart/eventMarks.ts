import type { Interval } from '../api/bars.ts';
import { localDate } from '../components/formatClock.ts';
import { isIntraday } from '../api/bars.ts';
import { intervalSeconds } from './syncTime.ts';

/**
 * Where a dated thing sits on the chart (LP2, ADR 0150): the calendar's events and your trades as
 * series markers. A marker sits on bar i only when the bar holds its time, `start_i <= t < end_i`:
 * never on a bar that ended before it, never snapped back to an earlier bar when no bar holds it
 * (a weekend's date, a holiday, a gap in the data): then it is not drawn.
 *
 * - **Daily and longer bars** hold an exchange day: a bar 'YYYY-MM-DD' holds its day (1D), its
 *   seven days (1W) or the rest of its month (1M). An instant (a fill) is read as its exchange
 *   day (`zone`: the symbol's), never the UTC or display day.
 * - **Intraday bars** (UTC seconds) hold `[time, time + interval)`. A day event goes on its day's
 *   first bar, or its last with `edge: 'last'` (an early close, earnings after the close).
 *
 * Only bar indexes come out: the chart shifts its times to the display zone, nothing here does.
 */
export type MarkAt = { day: string; edge: 'first' | 'last' } | { seconds: number };

/** A marker on bar `index` (of the bars given to `setBars`), its `id` reported by a click; its
 *  colour the chart theme's `tone`. */
export interface EventMark {
  index: number;
  id: string;
  position: 'belowBar' | 'aboveBar' | 'atPriceMiddle';
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  tone: 'up' | 'down' | 'line' | 'textMuted' | 'warning' | 'compare2';
  text?: string;
  price?: number;
}

const DAY_MS = 86_400_000;

function addDays(day: string, n: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + n * DAY_MS).toISOString().slice(0, 10);
}

function nextMonth(day: string): string {
  const [y = 1970, m = 1] = day.split('-').map(Number);
  return new Date(Date.UTC(y, m, 1)).toISOString().slice(0, 10);
}

/** Where a daily or longer bar's period ends (exclusive): the day after it, the next week's or
 *  the next month's first day. */
export function periodEnd(day: string, interval: Interval): string {
  if (interval === '1W') return addDays(day, 7);
  if (interval === '1M') return nextMonth(day);
  return addDays(day, 1);
}

/** The last index whose key is at or before `key` (keys ascending), or -1. */
function lastAtOrBefore<T>(keys: readonly T[], key: T): number {
  let lo = 0;
  let hi = keys.length - 1;
  let found = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if ((keys[mid] as T) <= key) {
      found = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return found;
}

/** The bar index of each mark, or null when no bar holds it (see the module comment). */
export function placeMarks(
  times: readonly (string | number)[],
  interval: Interval,
  zone: string,
  marks: readonly MarkAt[],
): (number | null)[] {
  // No bars, or bars of another interval while the chart's load (days on an intraday chart).
  if (times.length === 0 || (typeof times[0] === 'number') !== isIntraday(interval)) {
    return marks.map(() => null);
  }
  if (!isIntraday(interval)) {
    const days = times.map(String);
    return marks.map((mark) => {
      const day = 'day' in mark ? mark.day : localDate(mark.seconds, zone);
      const i = lastAtOrBefore(days, day);
      return i >= 0 && day < periodEnd(days[i] ?? '', interval) ? i : null;
    });
  }
  const starts = times.map(Number);
  const length = intervalSeconds(interval);
  const onDay = new Map<string, [number, number]>();
  starts.forEach((t, i) => {
    const day = localDate(t, zone);
    const held = onDay.get(day);
    onDay.set(day, [held?.[0] ?? i, i]);
  });
  return marks.map((mark) => {
    if ('day' in mark) {
      const held = onDay.get(mark.day);
      return held === undefined ? null : mark.edge === 'first' ? held[0] : held[1];
    }
    const i = lastAtOrBefore(starts, mark.seconds);
    return i >= 0 && mark.seconds < (starts[i] ?? 0) + length ? i : null;
  });
}

/** A real account's average cost of the symbol (XY16): a line on the price axis. */
export interface CostLine {
  price: number;
  title: string;
}
