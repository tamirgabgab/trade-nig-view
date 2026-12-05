import type { Metrics } from '../api/backtest.ts';
import { format, formatFraction } from './formatNumber.ts';

const pct = formatFraction;
const signedPct = (v: number | null) => format(v, 'fraction', { signed: true });
const ratio = (v: number | null) => format(v, 'ratio');

/** Each row's label and its formatting (the KPI strip reads the same, G3); `tone`: the gain or loss
 *  whose sign colours it (UX4). */
export const METRICS: {
  label: string;
  value: (m: Metrics) => string;
  tone?: (m: Metrics) => number | null;
}[] = [
  {
    label: 'Net profit',
    value: (m) => format(m.net_profit, 'money', { signed: true }),
    tone: (m) => m.net_profit,
  },
  { label: 'Net annual return', value: (m) => signedPct(m.cagr), tone: (m) => m.cagr },
  { label: 'Total return', value: (m) => signedPct(m.total_return), tone: (m) => m.total_return },
  { label: 'Max drawdown', value: (m) => pct(m.max_drawdown) },
  { label: 'Sharpe', value: (m) => ratio(m.sharpe) },
  { label: 'Trades', value: (m) => format(m.trades, 'count') },
  { label: 'Win rate', value: (m) => pct(m.win_rate) },
  { label: 'Profit factor', value: (m) => ratio(m.profit_factor) },
  { label: 'Exposure', value: (m) => pct(m.exposure) },
];
