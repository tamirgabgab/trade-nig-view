import type { Metrics } from '../api/backtest.ts';
import { direction, inColor } from './formatNumber.ts';
import f from './ForecastPanel.module.css';
import { METRICS } from './metricRows.ts';

/** A row's gain or loss direction for the cell's colour (UX4), if the row is one. */
function tone(row: (typeof METRICS)[number], m: Metrics) {
  return row.tone === undefined ? undefined : direction(row.tone(m));
}

/** A row's value; a coloured one (a gain or a loss) as `inColor` writes it. */
function shown(row: (typeof METRICS)[number], m: Metrics) {
  return row.tone === undefined ? row.value(m) : inColor(row.value(m));
}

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
        {(brief ? METRICS.slice(1, 6) : METRICS).map((row) => (
          <tr key={row.label}>
            <th scope="row">{row.label}</th>
            {you !== undefined && <td data-dir={tone(row, you)}>{shown(row, you)}</td>}
            <td data-dir={tone(row, strategy)}>{shown(row, strategy)}</td>
            <td data-dir={tone(row, held)}>{shown(row, held)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
