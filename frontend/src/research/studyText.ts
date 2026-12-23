import type { HorizonStats } from '../api/eventResearch.ts';
import { format } from '../components/formatNumber.ts';

/** How a study's numbers are written (NT5): a return, a rate, a statistic, and a value's bounds. */
export const pct = (x: number | null | undefined) => format(x, 'fraction', { signed: true });
export const rate = (x: number | null | undefined) => format(x, 'fraction');
export const stat = (x: number | null | undefined) => format(x, 'stat');
export const range = (b: HorizonStats['mean_ci'], show = pct) =>
  b == null ? '' : ` (${show(b.low)} to ${show(b.high)})`;
