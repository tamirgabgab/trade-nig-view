import type { Bar, Interval } from '../api/bars.ts';
import { barSeconds } from './visibleRange.ts';

/**
 * Time on one clock for charts of different intervals and markets (G9, ADR 0085): which bar of
 * one chart matches a bar or a time span of another. Pure functions over each chart's bar starts.
 *
 * A bar covers [start, end): intraday bars start at their UTC second; daily and longer bars at
 * midnight of their exchange (so a session's hours fall inside its day). A bar ends where the next
 * one starts or one interval after its own start, whichever is first: the last hourly bar of a
 * session ends at the close, not at the next morning's open.
 */

/** [start, end) in UTC seconds. */
export type Span = readonly [number, number];

const UNIT_SECONDS: Record<string, number> = {
  s: 1,
  m: 60,
  h: 3600,
  D: 86_400,
  W: 7 * 86_400,
  M: 31 * 86_400, // at most; a month bar ends at the next one's start anyway
};

/** Nominal length of one bar of `interval`, in seconds. */
export function intervalSeconds(interval: Interval): number {
  return Number(interval.slice(0, -1)) * (UNIT_SECONDS[interval.slice(-1)] ?? 0);
}

/**
 * Bar starts on the UTC clock. `offset` is the exchange's UTC offset (local minus UTC, seconds):
 * a daily bar's date starts at the exchange's midnight. One offset serves all bars: a daylight
 * saving hour moves a midnight boundary where no market trades.
 */
export function barStarts(bars: readonly Bar[], offset: number): number[] {
  return bars.map((bar) =>
    typeof bar.time === 'number' ? bar.time : barSeconds(bar.time) - offset,
  );
}

/** Where bar `i` ends (see the module comment). */
function endOf(starts: readonly number[], i: number, length: number): number {
  const start = starts[i] ?? 0;
  return Math.min(starts[i + 1] ?? Infinity, start + length);
}

/** [start, end) of bar `i`. */
export function barSpan(starts: readonly number[], i: number, length: number): Span {
  return [starts[i] ?? 0, endOf(starts, i, length)];
}

/** The first bar ending after `t` (ends grow with the index); `starts.length` when none does. */
function firstEndingAfter(starts: readonly number[], length: number, t: number): number {
  let lo = 0;
  let hi = starts.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (endOf(starts, mid, length) > t) hi = mid;
    else lo = mid + 1;
  }
  return lo;
}

/**
 * The bar to mark for another chart's bar spanning `span`: the first one overlapping it (a daily
 * bar → that day's first hour); when none does (that market was closed), the last one before it,
 * as of that moment; null when every bar is later.
 */
export function barAtSpan(starts: readonly number[], length: number, span: Span): number | null {
  const k = firstEndingAfter(starts, length, span[0]);
  if (k < starts.length && (starts[k] ?? Infinity) < span[1]) return k;
  return k > 0 ? k - 1 : null;
}

/** Bars that ended by `cutoff`, counted from the first (a replay shows only closed bars). */
export function closedBy(starts: readonly number[], length: number, cutoff: number): number {
  return firstEndingAfter(starts, length, cutoff);
}

/**
 * The fractional logical index (the chart's x) of time `t`. Bar k is drawn over [k - 0.5,
 * k + 0.5); time inside it maps linearly, time between two bars (a night) to the boundary, and
 * time before the first or after the last bar by the nominal length.
 */
export function logicalAt(starts: readonly number[], length: number, t: number): number {
  const n = starts.length;
  const first = starts[0];
  if (first === undefined) return 0;
  if (t < first) return (t - first) / length - 0.5;
  const k = Math.min(firstEndingAfter(starts, length, t), n - 1);
  const [start, end] = barSpan(starts, k, length);
  if (t < start) return k - 0.5; // the night before bar k
  if (t >= end) return k + 0.5 + (t - end) / length; // after the last bar
  return k - 0.5 + (t - start) / (end - start);
}

/** The time of a fractional logical index (the inverse of `logicalAt` outside nights). */
export function timeAt(starts: readonly number[], length: number, logical: number): number {
  const n = starts.length;
  const first = starts[0];
  if (first === undefined) return 0;
  const k = Math.floor(logical + 0.5);
  if (k < 0) return first + (logical + 0.5) * length;
  if (k > n - 1) return endOf(starts, n - 1, length) + (logical - (n - 0.5)) * length;
  const [start, end] = barSpan(starts, k, length);
  return start + (logical - (k - 0.5)) * (end - start);
}

/**
 * A visible range on the shared clock: from and to as times, with the empty bars right of the
 * last bar counted apart (in bars, not time: five days of room after a daily chart's last bar
 * would be 1440 empty bars on a 5-minute chart).
 */
export interface TimeRange {
  from: number;
  to: number;
  /** Bars of room right of the last bar (0 when the view ends inside the history). */
  ahead: number;
}

/** A chart's logical range as a `TimeRange`. */
export function toTimeRange(
  starts: readonly number[],
  length: number,
  range: { from: number; to: number },
): TimeRange {
  const last = starts.length - 0.5;
  const ahead = Math.max(0, range.to - last);
  return {
    from: timeAt(starts, length, range.from),
    to: timeAt(starts, length, range.to - ahead),
    ahead,
  };
}

/** A `TimeRange` as this chart's logical range; the room ahead is kept when it ends at its end. */
export function fromTimeRange(
  starts: readonly number[],
  length: number,
  range: TimeRange,
): { from: number; to: number } {
  const to = logicalAt(starts, length, range.to);
  return {
    from: logicalAt(starts, length, range.from),
    to: to >= starts.length - 0.5 ? to + range.ahead : to,
  };
}
