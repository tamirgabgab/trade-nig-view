import type { Sides } from '../api/backtest.ts';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';

type Stats = Sides['all'];

const ratio = (v: number | null) => format(v, 'ratio');
/** A trade's return: signed. */
const ret = (v: number | null) => format(v, 'fraction', { signed: true });

const ROWS: { label: string; value: (s: Stats) => string }[] = [
  { label: 'Trades', value: (s) => format(s.trades, 'count') },
  { label: 'Net profit', value: (s) => format(s.net_profit, 'money', { signed: true }) },
  { label: 'Win rate', value: (s) => formatFraction(s.win_rate) },
  { label: 'Profit factor', value: (s) => ratio(s.profit_factor) },
  { label: 'Average trade', value: (s) => ret(s.avg_return) },
  { label: 'Average win', value: (s) => ret(s.avg_win) },
  { label: 'Average loss', value: (s) => ret(s.avg_loss) },
  { label: 'Best trade', value: (s) => ret(s.best) },
  { label: 'Worst trade', value: (s) => ret(s.worst) },
  {
    label: 'Bars held, average',
    value: (s) => format(s.avg_bars, 'number'),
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
