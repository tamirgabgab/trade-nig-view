import type { RegimeLabel } from '../api/regime.ts';

/**
 * The statistics' formatters, shared by the analysis panels' tables and their verdict cards (G2)
 * so a number reads the same in both. A missing or non-finite value is a dash.
 */
const ok = (x: number | null | undefined): x is number =>
  x !== null && x !== undefined && Number.isFinite(x);

export const f2 = (x: number | null | undefined) => (ok(x) ? x.toFixed(2) : '—');
export const pct1 = (x: number | null | undefined) => (ok(x) ? `${(x * 100).toFixed(1)}%` : '—');
export const pct2 = (x: number | null | undefined) => (ok(x) ? `${(x * 100).toFixed(2)}%` : '—');
/** A whole amount of money, grouped. */
export const whole = (x: number) => x.toLocaleString(undefined, { maximumFractionDigits: 0 });
/** A result in multiples of the risk to the stop. */
export const rMultiple = (x: number | null | undefined) => (ok(x) ? `${x.toFixed(2)}R` : '—');

export const REGIME_LABELS: Record<RegimeLabel, string> = {
  trend: 'Trending',
  random: 'Random',
  reversion: 'Mean-reverting',
};
