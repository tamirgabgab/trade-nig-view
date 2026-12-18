/** Pure helpers for the learn drawer's SVG plots: scales, ticks and nearest-point lookup. */

export type Scale = (value: number) => number;

/** Map `[d0, d1]` onto `[r0, r1]` (linear, or logarithmic for positive domains). */
export function scale(
  [d0, d1]: readonly [number, number],
  [r0, r1]: readonly [number, number],
  log = false,
): Scale {
  const f = log ? Math.log : (v: number) => v;
  const a = f(d0);
  const span = f(d1) - a || 1;
  return (value) => r0 + ((f(value) - a) / span) * (r1 - r0);
}

/** About `count` round ticks (steps of 1, 2 or 5 x 10^k) covering `[min, max]`. */
export function niceTicks(min: number, max: number, count = 5): number[] {
  if (!(max > min)) return [min];
  const raw = (max - min) / count;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = ([1, 2, 5, 10].find((m) => m * magnitude >= raw) ?? 10) * magnitude;
  const ticks: number[] = [];
  for (let t = Math.ceil(min / step) * step; t <= max + step * 1e-9; t += step) {
    // eslint-disable-next-line no-restricted-syntax -- rounds the tick value (float noise), not display
    ticks.push(Math.abs(t) < step * 1e-9 ? 0 : Number(t.toPrecision(12)));
  }
  return ticks;
}

/**
 * Ticks for a log axis over positive `[min, max]`: 1, 2 and 5 x 10^k, or only the powers of ten
 * when those would be more than `count`; linear ticks when fewer than two fall inside.
 */
export function logTicks(min: number, max: number, count = 5): number[] {
  const all: number[] = [];
  for (let k = Math.floor(Math.log10(min)); k <= Math.ceil(Math.log10(max)); k += 1) {
    for (const m of [1, 2, 5]) {
      // eslint-disable-next-line no-restricted-syntax -- rounds the tick value (float noise), not display
      const t = Number((m * 10 ** k).toPrecision(12));
      if (t >= min && t <= max) all.push(t);
    }
  }
  const decades = all.filter((t) => Number.isInteger(Math.log10(t)));
  if (all.length <= count && all.length >= 2) return all;
  return decades.length >= 2 ? decades : niceTicks(min, max, Math.min(count, 4));
}

/** `[min, max]` of the finite values, padded by `pad` of the span (a flat series gets +-1). */
export function extent(values: readonly (number | null)[], pad = 0.08): [number, number] {
  let lo = Infinity;
  let hi = -Infinity;
  for (const v of values) {
    if (v === null || !Number.isFinite(v)) continue;
    lo = Math.min(lo, v);
    hi = Math.max(hi, v);
  }
  if (lo === Infinity) return [0, 1];
  if (hi - lo < 1e-12) return [lo - 1, hi + 1];
  const margin = (hi - lo) * pad;
  return [lo - margin, hi + margin];
}

/** Index of the value in ascending `xs` nearest to `x` (`xs` must not be empty). */
export function nearestIndex(xs: readonly number[], x: number): number {
  let lo = 0;
  let hi = xs.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if ((xs[mid] ?? 0) <= x) lo = mid;
    else hi = mid;
  }
  return Math.abs((xs[hi] ?? 0) - x) < Math.abs((xs[lo] ?? 0) - x) ? hi : lo;
}

/** Period ticks of the frequency plots (log axis, 2 to 200 bars). */
export const PERIOD_TICKS = [2, 5, 10, 20, 50, 100, 200];

/**
 * The room a left axis needs for its labels, in px (UT1): the widest label at `fontPx`, plus the
 * 4px gap to the plot and a 4px margin. Each character counts 0.62 em, a comma, a period or a
 * space 0.32 em: tabular digits are about 0.6 em, so a label never reaches past the edge.
 */
export function axisRoom(labels: readonly string[], fontPx: number): number {
  const em = (label: string) => 0.62 * label.length - 0.3 * (label.match(/[,. ]/g)?.length ?? 0);
  return Math.ceil(Math.max(0, ...labels.map(em)) * fontPx) + 8;
}
