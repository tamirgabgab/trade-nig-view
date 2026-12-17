import type { DrawdownPeriod } from '../api/backtest.ts';
import f from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { format, formatFraction } from './formatNumber.ts';
import styles from './RiskOverTime.module.css';

/** A count of sessions, its calendar days in the tooltip (XY1, answer 5). */
function Days({ trading, calendar }: { trading: number | null; calendar: number | null }) {
  if (trading === null || calendar === null) return <td>not yet</td>;
  return <td title={`${format(calendar, 'count')} calendar days`}>{format(trading, 'count')}</td>;
}

/**
 * The deepest periods under water of one equity (XY1), deepest first: the peak, the trough and
 * the recovery, the depth, and the sessions down, to recover and in all (the symbol's calendar).
 */
export function DrawdownPeriods({
  label,
  periods,
  zone,
}: {
  label: string;
  periods: readonly DrawdownPeriod[];
  zone: string;
}) {
  if (periods.length === 0) return <p className={f.note}>{label}: never under water.</p>;
  return (
    <table className={f.table} aria-label={`${label} drawdown periods`}>
      <caption className={styles.caption}>{label}</caption>
      <thead>
        <tr>
          <th scope="col">Start</th>
          <th scope="col">Trough</th>
          <th scope="col">Recovery</th>
          <th scope="col">Depth</th>
          <th scope="col" title="Sessions from the peak to the trough">
            Down
          </th>
          <th scope="col" title="Sessions from the trough back to the peak">
            To recover
          </th>
          <th scope="col" title="Sessions from the peak to the recovery, or to the last bar">
            Total
          </th>
        </tr>
      </thead>
      <tbody>
        {periods.map((p) => (
          <tr key={p.start_index}>
            <td>{formatBarTime(p.start, zone)}</td>
            <td>{formatBarTime(p.trough, zone)}</td>
            <td>{p.recovery === null ? 'not yet' : formatBarTime(p.recovery, zone)}</td>
            <td data-dir="down">{formatFraction(p.depth)}</td>
            <Days trading={p.trading_days_down} calendar={p.calendar_days_down} />
            <Days trading={p.trading_days_to_recover} calendar={p.calendar_days_to_recover} />
            <Days trading={p.trading_days} calendar={p.calendar_days} />
          </tr>
        ))}
      </tbody>
    </table>
  );
}
