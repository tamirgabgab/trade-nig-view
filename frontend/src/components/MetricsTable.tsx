import type { Metrics } from '../api/backtest.ts';
import f from './ForecastPanel.module.css';
import { formatFraction, formatPrice } from './formatNumber.ts';

const pct = formatFraction;
const ratio = (v: number | null) => (v === null ? '—' : v.toFixed(2));

const ROWS: { label: string; value: (m: Metrics) => string }[] = [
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

/** A run's metrics against buy-and-hold's over the same bars, net of costs (B1; brief: the five
 * rows an idea's card shows, C3; `you`: a practice's first, B6). */
export function MetricsTable({
  label,
  strategy,
  held,
  brief = false,
  you,
  name = 'Strategy',
}: {
  label: string;
  strategy: Metrics;
  held: Metrics;
  brief?: boolean;
  you?: Metrics | undefined;
  /** The `strategy` column's heading (a practice's own: "You"). */
  name?: string;
}) {
  return (
    <table className={f.table} aria-label={label}>
      <thead>
        <tr>
          <th scope="col">Net of costs</th>
          {you !== undefined && <th scope="col">You</th>}
          <th scope="col">{name}</th>
          <th scope="col">Buy &amp; hold</th>
        </tr>
      </thead>
      <tbody>
        {(brief ? ROWS.slice(1, 6) : ROWS).map((row) => (
          <tr key={row.label}>
            <th scope="row">{row.label}</th>
            {you !== undefined && <td>{row.value(you)}</td>}
            <td>{row.value(strategy)}</td>
            <td>{row.value(held)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
