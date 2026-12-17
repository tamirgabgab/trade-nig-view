import { useChartWidth } from '../planner/useChartWidth.ts';
import { formatDay } from './calendar.ts';
import styles from './EquityChart.module.css';
import { extent, niceTicks, scale } from './plotScale.ts';

const LEFT = 56;
const RIGHT = 12;
const TOP = 8;
const BOTTOM = 18;
const H = 130;

/** An SVG coordinate to a tenth of a pixel (geometry, not display text). */
const at = (v: number) => String(Math.round(v * 10) / 10);

export interface RollingLine {
  label: string;
  /** A value a session, null in the warm-up and where it is not defined. */
  values: readonly (number | null)[];
  /** `strategy` or `held`: the equity chart's two line styles. */
  look: 'strategy' | 'held';
}

/**
 * One rolling statistic over the run's sessions (XY1): a line a series, broken where a value is
 * missing, a dashed reference (0 for the Sharpe, 1 for the beta) and the first and last day.
 */
export function RollingChart({
  title,
  days,
  lines,
  reference,
  tick,
}: {
  title: string;
  days: readonly string[];
  lines: readonly RollingLine[];
  reference: number | null;
  tick: (value: number) => string;
}) {
  const [ref, width] = useChartWidth();
  const n = days.length;
  const values = lines.flatMap((l) => l.values.filter((v): v is number => v !== null));
  const [lo, hi] = extent(reference === null ? values : [...values, reference], 0.1);
  const y = scale([lo, hi], [H - BOTTOM, TOP]);
  const x = (i: number) => LEFT + ((width - LEFT - RIGHT) * i) / Math.max(n - 1, 1);
  const path = (series: readonly (number | null)[]) =>
    series
      .map((v, i) =>
        v === null ? '' : `${series[i - 1] == null ? 'M' : 'L'}${at(x(i))},${at(y(v))}`,
      )
      .join('');
  const lastOf = (series: readonly (number | null)[]) => series.findLast((v) => v !== null);
  const summary = lines
    .map((l) => {
      const last = lastOf(l.values);
      return `${l.label} ${last == null ? 'none' : tick(last)}`;
    })
    .join(' · ');
  return (
    <figure ref={ref} className={styles.figure}>
      <figcaption className={styles.head}>
        <span className={styles.readout}>
          {title} at the last: {summary}
        </span>
      </figcaption>
      <svg
        width={width}
        height={H}
        viewBox={`0 0 ${String(width)} ${String(H)}`}
        role="img"
        aria-label={`${title} at the last: ${summary}`}
      >
        {niceTicks(lo, hi, 3).map((t) => (
          <g key={t}>
            <line className={styles.grid} x1={LEFT} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
            <text className={styles.tick} x={LEFT - 4} y={y(t) + 3}>
              {tick(t)}
            </text>
          </g>
        ))}
        {reference !== null && (
          <line
            className={styles.split}
            x1={LEFT}
            x2={width - RIGHT}
            y1={y(reference)}
            y2={y(reference)}
          />
        )}
        {lines.map((l) => (
          <path key={l.label} className={styles[l.look]} d={path(l.values)} />
        ))}
        {n > 0 && (
          <>
            <text className={styles.date} x={LEFT} y={H - 4}>
              {formatDay(days[0] ?? '')}
            </text>
            <text className={`${styles.date} ${styles.end}`} x={width - RIGHT} y={H - 4}>
              {formatDay(days[n - 1] ?? '')}
            </text>
          </>
        )}
      </svg>
    </figure>
  );
}
