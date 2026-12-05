import type { RegimeLabel } from '../api/regime.ts';
import { format } from './formatNumber.ts';

/**
 * The statistics' formatters, shared by the analysis panels' tables and their verdict cards (G2)
 * so a number reads the same in both. A missing or non-finite value is a dash.
 */
export const f2 = (x: number | null | undefined) => format(x, 'ratio');
/** A fraction as a percent (0.0841 -> "8.41%"). */
export const pct2 = (x: number | null | undefined) => format(x, 'fraction');
/** An amount of money, grouped (UX4: with its cents). */
export const money = (x: number) => format(x, 'money');
/** A result in multiples of the risk to the stop. */
export const rMultiple = (x: number | null | undefined) => {
  const text = format(x, 'ratio');
  return text === '—' ? text : `${text}R`;
};

export const REGIME_LABELS: Record<RegimeLabel, string> = {
  trend: 'Trending',
  random: 'Random',
  reversion: 'Mean-reverting',
};
