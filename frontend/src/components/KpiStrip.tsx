import type { Ref } from 'react';

import type { Metrics } from '../api/backtest.ts';
import styles from './KpiStrip.module.css';
import { METRICS } from './metricRows.ts';

const KPIS = ['Net profit', 'Net annual return', 'Sharpe', 'Max drawdown', 'Trades'];
const ROWS = KPIS.map((label) => METRICS.find((row) => row.label === label)).filter(
  (row) => row !== undefined,
);

/**
 * The run's five headline numbers over every run tab (G3, ADR 0075), net profit first and larger,
 * each with buy-and-hold's under it; formatted as the Performance table formats them.
 */
export function KpiStrip({
  strategy,
  held,
  ref,
}: {
  strategy: Metrics;
  held: Metrics;
  ref?: Ref<HTMLDListElement>;
}) {
  return (
    <dl ref={ref} className={styles.strip} aria-label="Key numbers">
      {ROWS.map((row, i) => (
        <div key={row.label} className={i === 0 ? styles.lead : styles.kpi}>
          <dt className={styles.label}>{row.label}</dt>
          <dd className={styles.value}>{row.value(strategy)}</dd>
          <dd className={styles.held}>Buy &amp; hold {row.value(held)}</dd>
        </div>
      ))}
    </dl>
  );
}
