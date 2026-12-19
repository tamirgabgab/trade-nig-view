/**
 * The chart navigator's arithmetic (UT8): bar indexes against a share of the strip's width, and the
 * window's moves. A window is the chart's visible logical range (fractional bar indexes); the strip
 * spans the bars loaded, index 0 at its left edge and the last bar at its right.
 */
import type { LogicalRange } from '../chart/seriesData.ts';

/** The narrowest window an edge drag leaves, in bars. */
export const MIN_BARS = 10;
/** The points the line of closes keeps at most: one per bucket of bars. */
export const MAX_POINTS = 600;

/** Bar index `i` as a share of the strip (0 left, 1 right). */
export function share(i: number, count: number): number {
  return count < 2 ? 0 : i / (count - 1);
}

/** The bar index at share `s` of the strip. */
export function indexAt(s: number, count: number): number {
  return s * Math.max(count - 1, 0);
}

/**
 * The line of closes as SVG points in a 0..1 box (y down: the highest close at 0). Bars are
 * bucketed to at most `MAX_POINTS`, each bucket by its last close, so a long 1m history stays light.
 */
export function outline(closes: readonly number[]): string {
  const n = closes.length;
  if (n < 2) return '';
  const step = Math.max(1, Math.ceil(n / MAX_POINTS));
  const picks: number[] = [];
  for (let i = step - 1; i < n; i += step) picks.push(i);
  if (picks.at(-1) !== n - 1) picks.push(n - 1);
  let lo = Infinity;
  let hi = -Infinity;
  for (const c of closes) {
    lo = Math.min(lo, c);
    hi = Math.max(hi, c);
  }
  const span = hi - lo || 1;
  const xy = (i: number) => `${round(share(i, n))},${round((hi - (closes[i] ?? lo)) / span)}`;
  if (picks[0] !== 0) picks.unshift(0);
  return picks.map(xy).join(' ');
}

const round = (v: number) => Math.round(v * 10_000) / 10_000;

/**
 * Keep a window inside what can be shown: its left edge not before the first bar, and no more
 * than half of it past the last bar (the chart's right margin lives there).
 */
export function clampWindow(from: number, to: number, count: number): LogicalRange {
  const width = to - from;
  const last = Math.max(count - 1, 0);
  const left = Math.min(Math.max(from, 0), Math.max(last - width / 2, 0));
  return { from: left, to: left + width };
}

/** The window `start` moved by `bars`, its width kept. */
export function moveWindow(start: LogicalRange, bars: number, count: number): LogicalRange {
  return clampWindow(start.from + bars, start.to + bars, count);
}

/** The window centred on bar `index`, its width kept (a click beside the box). */
export function centreOn(range: LogicalRange, index: number, count: number): LogicalRange {
  const half = (range.to - range.from) / 2;
  return clampWindow(index - half, index + half, count);
}

/** One edge of `start` moved to bar `index`, the other kept, never narrower than `MIN_BARS`. */
export function resizeWindow(
  start: LogicalRange,
  edge: 'from' | 'to',
  index: number,
  count: number,
): LogicalRange {
  const last = Math.max(count - 1, 0);
  if (edge === 'from') {
    return { from: Math.max(0, Math.min(index, start.to - MIN_BARS)), to: start.to };
  }
  const to = Math.min(Math.max(index, start.from + MIN_BARS), last + (start.to - start.from) / 2);
  return { from: start.from, to };
}
