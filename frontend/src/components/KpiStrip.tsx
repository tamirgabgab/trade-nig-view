import type { Ref } from 'react';

import type { Metrics } from '../api/backtest.ts';
import { Kpi } from './Kpi.tsx';
import styles from './KpiStrip.module.css';
import { METRICS } from './metricRows.ts';

const KPIS = ['Net profit', 'Net annual return', 'Sharpe', 'Max drawdown', 'Trades'];
const ROWS = KPIS.map((label) => METRICS.find((row) => row.label === label)).filter(
  (row) => row !== undefined,
);

/**
 * The run's five headline numbers over every run tab (G3, ADR 0075; UX3: each a Kpi), net profit first and larger,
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
        <Kpi
          key={row.label}
          label={row.label}
          value={row.value(strategy)}
          sub={`Buy & hold ${row.value(held)}`}
          tone={row.tone?.(strategy)}
          lead={i === 0}
        />
      ))}
    </dl>
  );
}
