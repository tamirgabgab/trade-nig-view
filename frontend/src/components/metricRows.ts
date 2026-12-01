import type { Metrics } from '../api/backtest.ts';
import { formatFraction, formatPrice } from './formatNumber.ts';

const pct = formatFraction;
const ratio = (v: number | null) => (v === null ? '—' : v.toFixed(2));

/** Each row's label and its formatting (the KPI strip reads the same, G3). */
export const METRICS: { label: string; value: (m: Metrics) => string }[] = [
  { label: 'Net profit', value: (m) => formatPrice(m.net_profit, 0) },
  { label: 'Net annual return', value: (m) => pct(m.cagr) },
  { label: 'Total return', value: (m) => pct(m.total_return) },
  { label: 'Max drawdown', value: (m) => pct(m.max_drawdown) },
  { label: 'Sharpe', value: (m) => ratio(m.sharpe) },
  { label: 'Trades', value: (m) => String(m.trades) },
  { label: 'Win rate', value: (m) => pct(m.win_rate) },
  { label: 'Profit factor', value: (m) => ratio(m.profit_factor) },
  { label: 'Exposure', value: (m) => pct(m.exposure) },
];
