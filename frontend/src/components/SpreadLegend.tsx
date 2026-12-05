import { TriangleAlert } from 'lucide-react';

import { SPREAD_COLOR, type SpreadBar } from '../api/spread.ts';
import { format } from './formatNumber.ts';
import styles from './IndicatorLegend.module.css';

interface SpreadLegendProps {
  /** The spread of the bar under the pointer (else the last bar); undefined: none. */
  bar: SpreadBar | undefined;
  loaded: number;
  total: number;
  error: Error | null;
}

/** The spread pane's legend: the bar's spread in cents and bps, and the chunks still loading. */
export function SpreadLegend({ bar, loaded, total, error }: SpreadLegendProps) {
  return (
    <ul className={styles.list} aria-label="Spread pane">
      <li className={styles.row}>
        <span className={styles.label}>Spread</span>
        <span className={styles.value} data-output="spread">
          <span className={styles.swatch} style={{ background: SPREAD_COLOR }} aria-hidden="true" />
          {bar === undefined ? '—' : `${format(bar.cents, 'number')} c · ${format(bar.bps, 'bps')}`}
        </span>
        {error === null && loaded < total && (
          <span className={styles.note}>
            loading {loaded}/{total}
          </span>
        )}
        {error !== null && (
          <span className={styles.error} role="alert" title={error.message}>
            <TriangleAlert size={14} aria-hidden="true" />
            <span className={styles.errorText}>{error.message}</span>
          </span>
        )}
      </li>
    </ul>
  );
}
