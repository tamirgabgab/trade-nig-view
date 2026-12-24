/**
 * Range buttons (1D … All) as pure math: which interval a range uses and which bars it shows.
 * No lightweight-charts import, so the calendar logic is unit-testable.
 */
import type { Bar, Interval } from '../api/bars.ts';
import { RIGHT_OFFSET_BARS, type LogicalRange } from './seriesData.ts';
import { toZoneSeconds } from './timeZone.ts';

export const RANGES = ['1D', '5D', '1M', '3M', '6M', 'YTD', '1Y', '5Y', 'All'] as const;
export type RangeId = (typeof RANGES)[number];

export function isRangeId(value: unknown): value is RangeId {
  return typeof value === 'string' && (RANGES as readonly string[]).includes(value);
}

/**
 * Interval each range switches to, as TradingView does (it picks a bar size that fits the span).
 * 1D shows 1m bars, 5D 5m, 1M 30m, 3M 1h, 6M 4h, 5Y weekly and All monthly.
 */
export const RANGE_INTERVAL: Record<RangeId, Interval> = {
  '1D': '1m',
  '5D': '5m',
  '1M': '30m',
  '3M': '1h',
  '6M': '4h',
  YTD: '1D',
  '1Y': '1D',
  '5Y': '1W',
  All: '1M',
};

export const RANGE_LABEL: Record<RangeId, string> = {
  '1D': '1 day',
  '5D': '5 days',
  '1M': '1 month',
  '3M': '3 months',
  '6M': '6 months',
  YTD: 'Year to date',
  '1Y': '1 year',
  '5Y': '5 years',
  All: 'All data',
};

const SECONDS_PER_DAY = 86_400;

/**
 * A bar's start as UTC epoch seconds: intraday times already are; a daily 'YYYY-MM-DD' counts as
 * 00:00 UTC of that date (the backend's convention, also the `before=` paging cursor).
 */
export function barSeconds(time: Bar['time']): number {
  if (typeof time === 'number') return time;
  return Date.parse(`${time}T00:00:00Z`) / 1000;
}

/** UTC midnight `months` calendar months before the date of `seconds` (day clamped to month end). */
function monthsBack(seconds: number, months: number): number {
  const day = new Date(seconds * 1000);
  const year = day.getUTCFullYear();
  const month = day.getUTCMonth() - months;
  const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  return Date.UTC(year, month, Math.min(day.getUTCDate(), lastDay)) / 1000;
}

/** Where a symbol trades: its exchange zone, and the local start of a session over midnight. */
export interface SessionClock {
  timezone: string;
  /** 'HH:MM' (futures, forex: the session belongs to the next day), or null. */
  sessionStart: string | null;
}

const UTC_CLOCK: SessionClock = { timezone: 'UTC', sessionStart: null };

/** The session (an exchange date, as whole days) of each bar start. */
function sessionDays(times: readonly number[], clock: SessionClock): number[] {
  const [h = 0, m = 0] = (clock.sessionStart ?? '00:00').split(':').map(Number);
  // A session that starts at 18:00 counts from then as the next day's.
  const ahead = clock.sessionStart === null ? 0 : SECONDS_PER_DAY - (h * 60 + m) * 60;
  return toZoneSeconds(times, clock.timezone).map((t) => Math.floor((t + ahead) / SECONDS_PER_DAY));
}

/**
 * First second a range shows, given the bars' start times (sorted, UTC seconds).
 * Day ranges count sessions by the exchange's date (`clock`), so 5D after a weekend still shows
 * five sessions, a US stock's after-hours past midnight UTC stays in its day, and a futures session
 * from Sunday evening is Monday's; they start at the session's first bar once a bar of the session
 * before it is loaded (an older page may hold its start). Month and year ranges count calendar
 * time back from the last bar. `All` returns -Infinity (every bar, after all history is loaded).
 */
export function rangeStart(
  id: RangeId,
  times: readonly number[],
  clock: SessionClock = UTC_CLOCK,
): number {
  const last = times.at(-1);
  if (last === undefined || id === 'All') return Number.NEGATIVE_INFINITY;
  switch (id) {
    case '1D':
    case '5D': {
      const sessions = id === '1D' ? 1 : 5;
      const days = sessionDays(times, clock);
      let seen = 0;
      for (let i = days.length - 1; i >= 0; i--) {
        if (days[i] !== days[i + 1]) seen += 1;
        if (seen > sessions) return times[i + 1] ?? Number.NEGATIVE_INFINITY;
      }
      return Number.NEGATIVE_INFINITY;
    }
    case '1M':
      return monthsBack(last, 1);
    case '3M':
      return monthsBack(last, 3);
    case '6M':
      return monthsBack(last, 6);
    case 'YTD':
      return Date.UTC(new Date(last * 1000).getUTCFullYear(), 0, 1) / 1000;
    case '1Y':
      return monthsBack(last, 12);
    case '5Y':
      return monthsBack(last, 60);
  }
}

/** Index of the first bar starting at or after `start` (bars.length if none). */
export function firstIndexFrom(times: readonly number[], start: number): number {
  let lo = 0;
  let hi = times.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if ((times[mid] ?? 0) < start) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/**
 * Logical range that shows every bar from `start` to the last one, plus the right offset.
 * Half a bar of padding on the left keeps the first candle whole.
 */
export function logicalRangeFrom(
  times: readonly number[],
  start: number,
  rightOffset = RIGHT_OFFSET_BARS,
): LogicalRange {
  const last = Math.max(times.length - 1, 0);
  const first = Math.min(firstIndexFrom(times, start), last);
  return { from: first - 0.5, to: last + rightOffset };
}

/** The bars a layout saw: its first and last, and the empty bars after the last one when that was
 *  the newest (null: the view ended inside the history, or an older ChartLab saved it). */
export interface SavedRange {
  from: Bar['time'];
  to: Bar['time'];
  ahead: number | null;
}

/** The view to save of these bars. */
export function saveRange(
  bars: readonly Pick<Bar, 'time'>[],
  range: LogicalRange,
): SavedRange | null {
  const last = bars.length - 1;
  const at = (i: number) => bars[Math.min(Math.max(Math.round(i), 0), last)]?.time;
  const [from, to] = [at(range.from), at(range.to)];
  if (from === undefined || to === undefined) return null;
  const ahead = Math.round(range.to) - last;
  return { from, to, ahead: ahead < 0 ? null : ahead };
}

/**
 * A saved view over the bars loaded now (`times`, not empty). One that showed the newest bar shows
 * the newest bar again, at the same zoom and with the same room after it, however many bars came
 * since. `look`: Settings' right margin, for a view on the newest bar with no room saved, and
 * its bars at open, for one whose bars are not loaded.
 */
export function restoreRange(
  times: readonly number[],
  saved: SavedRange,
  look: { rightMargin: number; barsAtOpen: number },
): LogicalRange {
  const last = times.length - 1;
  const at = (time: Bar['time']) => Math.min(firstIndexFrom(times, barSeconds(time)), last);
  const [from, to] = [at(saved.from), at(saved.to)];
  const ahead = saved.ahead ?? (to === last ? look.rightMargin : null);
  if (ahead === null) return { from, to };
  // Its first bar is older than the loaded ones: how many it saw is not known.
  const cut = (times[0] ?? 0) > barSeconds(saved.from);
  const seen = cut ? Math.max(to - from, look.barsAtOpen - 1) : to - from;
  return { from: Math.max(last - seen, 0), to: last + ahead };
}
