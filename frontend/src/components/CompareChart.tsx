import { useChartWidth } from '../planner/useChartWidth.ts';
import { formatDay } from './calendar.ts';
import { decimate, highest, lowest } from './equityCurve.ts';
import styles from './CompareChart.module.css';
import { localDate } from './formatClock.ts';
import { formatFraction } from './formatNumber.ts';
import { extent, niceTicks, scale } from './plotScale.ts';

const LEFT = 60;
const RIGHT = 12;
const TOP = 8;
const BOTTOM = 18;
const TICKS = 5;
const NARROW = 420;

// eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not display
const px = (v: number) => v.toFixed(1);

export interface Curve {
  label: string;
  /** UTC seconds. */
  x: readonly number[];
  /** Cumulative return (0.1: +10%). */
  y: readonly number[];
}

/**
 * Two runs' equities as a cumulative return from each one's capital, on one time axis from the
 * earlier first bar to the later last one (XY2): A a line in the accent colour, B a dashed one.
 * A `marker` (XY11: the holdout's first day) is a dotted vertical line with its label.
 */
export function CompareChart({
  a,
  b,
  height,
  marker,
}: {
  a: Curve;
  b: Curve;
  height: number;
  marker?: { x: number; label: string };
}) {
  const [ref, width] = useChartWidth();
  const H = Math.max(height, 120);
  const t0 = Math.min(a.x[0] ?? 0, b.x[0] ?? 0);
  const t1 = Math.max(a.x.at(-1) ?? 1, b.x.at(-1) ?? 1);
  const x = scale([t0, t1 > t0 ? t1 : t0 + 1], [LEFT, width - RIGHT]);
  const [lo, hi] = extent([lowest(a.y), highest(a.y), lowest(b.y), highest(b.y), 0], 0.06);
  const y = scale([lo, hi], [H - BOTTOM, TOP]);
  const columns = Math.max(width - LEFT - RIGHT, 1);
  const path = (c: Curve) =>
    decimate(c.y, columns)
      .map((i, k) => `${k === 0 ? 'M' : 'L'}${px(x(c.x[i] ?? 0))},${px(y(c.y[i] ?? 0))}`)
      .join('');
  const day = (t: number) => formatDay(localDate(t, 'UTC'));
  // A narrow chart (the chat's card, XY11) keeps its first and last dates only: they would overlap.
  const ticks = width < NARROW ? 2 : TICKS;
  const dates = Array.from({ length: ticks }, (_, k) => t0 + ((t1 - t0) * k) / (ticks - 1));
  const end = (c: Curve) => formatFraction(c.y.at(-1) ?? 0);
  const summary = `Cumulative return from ${day(t0)} to ${day(t1)}: A ${a.label} ended at ${end(a)}, B ${b.label} at ${end(b)}`;

  return (
    <figure ref={ref} className={styles.figure}>
      <figcaption className={styles.legend}>
        <span className={styles.aKey}>A {a.label}</span> {end(a)} ·{' '}
        <span className={styles.bKey}>B {b.label}</span> {end(b)}
      </figcaption>
      <svg
        width={width}
        height={H}
        viewBox={`0 0 ${String(width)} ${String(H)}`}
        role="img"
        aria-label={summary}
      >
        {niceTicks(lo, hi, 4).map((t) => (
          <g key={t}>
            <line
              className={t === 0 ? styles.zero : styles.grid}
              x1={LEFT}
              x2={width - RIGHT}
              y1={y(t)}
              y2={y(t)}
            />
            <text className={styles.tick} x={LEFT - 4} y={y(t) + 3}>
              {formatFraction(t)}
            </text>
          </g>
        ))}
        {marker !== undefined && (
          <g>
            <line
              className={styles.marker}
              x1={x(marker.x)}
              x2={x(marker.x)}
              y1={TOP}
              y2={H - BOTTOM}
            />
            <text className={styles.tick} x={x(marker.x) - 4} y={TOP + 10}>
              {marker.label}
            </text>
          </g>
        )}
        {a.x.length > 1 && <path className={styles.a} d={path(a)} />}
        {b.x.length > 1 && <path className={styles.b} d={path(b)} />}
        {dates.map((t, k) => (
          <text
            key={t}
            className={[
              styles.date,
              k === 0 ? '' : k === ticks - 1 ? styles.end : styles.middle,
            ].join(' ')}
            x={x(t)}
            y={H - 4}
          >
            {day(t)}
          </text>
        ))}
      </svg>
    </figure>
  );
}
