import type { Bar } from '../api/bars.ts';

/**
 * Volume profile (SA1): how much volume traded at each price in a window of the chart's bars.
 *
 * The window's price span [L, H] (lowest low, highest high of its bars with volume) is cut into
 * `rows` equal rows of height h = (H - L) / rows. Each bar's volume is spread evenly over its own
 * range [low, high]: row k gets v * |[low, high] ∩ [L + kh, L + (k+1)h]| / (high - low). A bar
 * with high == low puts all of its volume in the row of that price; a price exactly on a row's
 * top edge belongs to the row above, and H itself to the top row. A window whose span is one
 * price (H == L) has one row.
 *
 * The volume is "up" when the bar's close >= its open (ties count as up), else "down".
 * The point of control (POC) is the row with the most volume (the lowest such row on a tie).
 * The value area starts at the POC and grows one row at a time towards the neighbour with more
 * volume (the row above on a tie, the only one at an edge) until it holds `valueArea` of the
 * window's volume. ChartLab's rule, stated here; other platforms' rules differ in detail.
 */

export const PROFILE_ROWS = 24;
export const VALUE_AREA = 0.7;

export interface ProfileRow {
  low: number;
  high: number;
  up: number;
  down: number;
}

export interface Profile {
  rows: ProfileRow[];
  total: number;
  /** Row index of the point of control. */
  poc: number;
  /** First and last row of the value area (inclusive). */
  valueLow: number;
  valueHigh: number;
}

/** The profile of `bars[from..to]` (inclusive, clamped); null without volume in the window. */
export function volumeProfile(
  bars: readonly Bar[],
  from: number,
  to: number,
  rows = PROFILE_ROWS,
  valueArea = VALUE_AREA,
): Profile | null {
  const window = bars
    .slice(Math.max(0, Math.floor(from)), Math.min(bars.length - 1, Math.floor(to)) + 1)
    .filter(
      (b) => b.volume > 0 && Number.isFinite(b.volume) && Number.isFinite(b.low) && b.high >= b.low,
    );
  if (window.length === 0) return null;
  // A loop, not Math.min(...): a long fixed range can pass the engine's argument limit.
  let [lo, hi] = [Infinity, -Infinity];
  for (const b of window) [lo, hi] = [Math.min(lo, b.low), Math.max(hi, b.high)];
  const n = hi > lo ? rows : 1;
  const h = (hi - lo) / n;
  const out: ProfileRow[] = Array.from({ length: n }, (_, k) => ({
    low: lo + k * h,
    high: k === n - 1 ? hi : lo + (k + 1) * h,
    up: 0,
    down: 0,
  }));
  const rowOf = (price: number) => (h === 0 ? 0 : Math.min(n - 1, Math.floor((price - lo) / h)));
  for (const b of window) {
    const side = b.close >= b.open ? 'up' : 'down';
    for (const row of out.slice(rowOf(b.low), rowOf(b.high) + 1)) {
      const overlap = Math.min(b.high, row.high) - Math.max(b.low, row.low);
      if (b.high === b.low)
        row[side] += b.volume; // one row: its own
      else if (overlap > 0) row[side] += (b.volume * overlap) / (b.high - b.low);
    }
  }
  const volume = out.map((r) => r.up + r.down);
  const at = (k: number) => volume[k] ?? -1; // -1 past an edge: never chosen
  const total = volume.reduce((a, v) => a + v, 0);
  const poc = volume.indexOf(Math.max(...volume)); // at most `rows` values
  let [a, z, held] = [poc, poc, at(poc)];
  while (held < valueArea * total && (a > 0 || z < n - 1)) {
    if (at(z + 1) >= at(a - 1)) held += at(++z);
    else held += at(--a);
  }
  return { rows: out, total, poc, valueLow: a, valueHigh: z };
}
