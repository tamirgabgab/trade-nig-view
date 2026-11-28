import type { Sides } from '../api/backtest.ts';
import f from './ForecastPanel.module.css';
import { formatFraction, formatPrice } from './formatNumber.ts';

type Stats = Sides['all'];

const ratio = (v: number | null) => (v === null ? '—' : v.toFixed(2));

const ROWS: { label: string; value: (s: Stats) => string }[] = [
  { label: 'Trades', value: (s) => String(s.trades) },
  { label: 'Net profit', value: (s) => formatPrice(s.net_profit, 0) },
  { label: 'Win rate', value: (s) => formatFraction(s.win_rate) },
  { label: 'Profit factor', value: (s) => ratio(s.profit_factor) },
  { label: 'Average trade', value: (s) => formatFraction(s.avg_return) },
  { label: 'Average win', value: (s) => formatFraction(s.avg_win) },
  { label: 'Average loss', value: (s) => formatFraction(s.avg_loss) },
  { label: 'Best trade', value: (s) => formatFraction(s.best) },
  { label: 'Worst trade', value: (s) => formatFraction(s.worst) },
  {
    label: 'Bars held, average',
    value: (s) => (s.avg_bars === null ? '—' : s.avg_bars.toFixed(1)),
  },
];

/** The closed trades of both sides, of the long ones and of the short ones (B2). */
export function TradeStatsTable({ sides }: { sides: Sides }) {
  return (
    <table className={f.table} aria-label="Trades by side">
      <thead>
        <tr>
          <th scope="col">Trades</th>
          <th scope="col">All</th>
          <th scope="col">Long</th>
          <th scope="col">Short</th>
        </tr>
      </thead>
      <tbody>
        {ROWS.map((row) => (
          <tr key={row.label}>
            <th scope="row">{row.label}</th>
            <td>{row.value(sides.all)}</td>
            <td>{row.value(sides.long)}</td>
            <td>{row.value(sides.short)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
