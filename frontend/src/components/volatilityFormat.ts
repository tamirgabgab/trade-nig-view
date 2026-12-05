import type { Volatility, VolSqueeze } from '../api/volatility.ts';
import { format } from './formatNumber.ts';

/** Human labels of the cone's calendar horizons. */
export const HORIZON_LABELS: Record<string, string> = {
  week: 'Week',
  month: 'Month',
  quarter: 'Quarter',
  half: 'Half year',
  year: 'Year',
};

/** A per-bar volatility (fraction) as % a year or % a bar. */
export function volScale(v: Volatility, annual: boolean): number {
  return 100 * (annual ? Math.sqrt(v.barsPerYear) : 1);
}

export const pct0 = (x: number | null) => format(x, 'fraction');

/** What the squeeze says of an expansion: its interval against the base rate (null: no interval). */
export function expansionEvidence(s: VolSqueeze | null): string | null {
  if (s === null || s.p === null || s.ci[0] === null || s.ci[1] === null) return null;
  if (s.ci[0] > s.baseRate) return 'more likely than after any bar';
  if (s.ci[1] < s.baseRate) return 'less likely than after any bar';
  return 'no evidence either way (the interval holds the base rate)';
}
