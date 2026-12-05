import { format } from './formatNumber.ts';
import type { Gauge } from './verdicts.ts';
import styles from './VerdictCard.module.css';

/**
 * A rank 0–100 as a horizontal bar: a mark at the rank and, for the squeeze's rank, its zone (at
 * the threshold or below) shaded.
 */
export function RankGauge({ gauge }: { gauge: Gauge }) {
  const at = Math.min(Math.max(gauge.rank, 0), 100);
  return (
    <div className={styles.gauge}>
      <span className={styles.gaugeLabel}>{gauge.label}</span>
      <div
        className={styles.track}
        role="meter"
        aria-label={gauge.label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(at)}
        aria-valuetext={`${format(at, 'count')} of 100${
          gauge.threshold === null ? '' : `, a squeeze at ${String(gauge.threshold)} or below`
        }`}
      >
        {gauge.threshold !== null && (
          <span className={styles.zone} style={{ width: `${String(gauge.threshold)}%` }} />
        )}
        <span className={styles.mark} style={{ left: `${String(at)}%` }} />
      </div>
      <span className={styles.gaugeEnds} aria-hidden="true">
        <span>0</span>
        <span>100</span>
      </span>
    </div>
  );
}
