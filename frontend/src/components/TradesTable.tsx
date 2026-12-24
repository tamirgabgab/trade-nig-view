import type { BacktestTrade } from '../api/backtest.ts';
import f from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { format, formatFraction, formatPrice, inColor } from './formatNumber.ts';
import { Gain } from './Gain.tsx';
import styles from './BacktestPanel.module.css';
import { Term } from './Term.tsx';

/** The net profit after each trade. */
function cumulative(trades: readonly BacktestTrade[]): number[] {
  const out: number[] = [];
  let sum = 0;
  for (const t of trades) {
    sum += t.pnl;
    out.push(sum);
  }
  return out;
}

/** Every trade of the run, with the running net profit; a trade's number scrolls the chart to it
 * (B2). MFE and MAE are the best and worst move against the entry price while it was open. */
export function TradesTable({
  trades,
  zone,
  onPick,
}: {
  trades: readonly BacktestTrade[];
  zone: string;
  onPick: (trade: BacktestTrade) => void;
}) {
  const totals = cumulative(trades);
  if (trades.length === 0) return <p className={f.note}>No trades in this run.</p>;
  return (
    <table className={`${f.table} ${styles.trades}`} aria-label="Trades">
      <thead>
        <tr>
          {[
            '#',
            'Side',
            'Entry',
            'Price',
            'Exit',
            'Price',
            'Why',
            'Bars',
            'Net P&L',
            'Return',
            'Cumulative',
            'MFE',
            'MAE',
          ].map((h, i) => (
            <th key={i} scope="col">
              <Term>{h}</Term>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {trades.map((t, i) => (
          <tr key={i} className={t.ret > 0 ? styles.win : styles.loss}>
            <td>
              <button
                type="button"
                className={styles.pick}
                aria-label={`Show trade ${String(i + 1)} on the chart`}
                onClick={() => {
                  onPick(t);
                }}
              >
                {i + 1}
              </button>
            </td>
            <td>{t.side}</td>
            <td>{formatBarTime(t.entry_time, zone)}</td>
            <td>{formatPrice(t.entry_price, 2)}</td>
            <td>{formatBarTime(t.exit_time, zone)}</td>
            <td>{formatPrice(t.exit_price, 2)}</td>
            <td>{t.reason}</td>
            <td>{t.bars}</td>
            {/* Coloured by the row (a win or a loss): "red only" drops their minus. */}
            <td>{inColor(format(t.pnl, 'money', { signed: true }))}</td>
            <td>{inColor(formatFraction(t.ret))}</td>
            <td>
              <Gain value={totals[i]} text={format(totals[i] ?? 0, 'money', { signed: true })} />
            </td>
            <td>{formatFraction(t.mfe)}</td>
            <td>{formatFraction(t.mae)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
