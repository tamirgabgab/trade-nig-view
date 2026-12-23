import { METRICS, type Metric } from '../api/evaluate.ts';
import { format, formatFraction } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';

/** The Evaluate section's words and numbers (B4). */

export const metricLabel = (metric: Metric) => METRICS.find(([m]) => m === metric)?.[1] ?? metric;

/** A metric as its table shows it. */
export function metricText(metric: Metric, value: number | null | undefined): string {
  if (metric === 'cagr') return formatFraction(value);
  if (metric === 'net_profit') return format(value, 'money');
  return format(value, 'ratio');
}

/** The Deflated Sharpe among the trials of the rules on the symbol. */
export function trialsText(trials: number, dsr: number | null | undefined, symbol: string): string {
  const of = `${String(trials)} ${trials === 1 ? 'configuration' : 'configurations'} of these rules tried on ${symbolName(symbol)}`;
  return dsr === null || dsr === undefined
    ? `${of}; no Deflated Sharpe (no returns to judge).`
    : `Deflated Sharpe ${formatFraction(dsr)} after ${of} (95% and above: unlikely to be luck alone).`;
}
