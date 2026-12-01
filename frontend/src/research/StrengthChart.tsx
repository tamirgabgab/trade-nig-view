import { useState, type PointerEvent } from 'react';

import { extent, niceTicks, scale } from '../components/plotScale.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { signedPercent } from './format.ts';
import styles from './Research.module.css';

const LEFT = 48;
const RIGHT = 12;
const TOP = 10;
const BOTTOM = 22;
const HEIGHT = 280;

/**
 * A relative strength line, 100 at its first day: one series on one axis, the 100 line dashed,
 * and the day under the pointer read out above the plot (its value and its trend).
 */
export function StrengthChart({
  time,
  rs,
  trend,
  label,
}: {
  time: readonly string[];
  rs: readonly (number | null)[];
  trend: readonly (number | null)[];
  /** What the line is, for the chart's name: "XLK against SPY". */
  label: string;
}) {
  const [ref, width] = useChartWidth();
  const [hover, setHover] = useState<number | null>(null);
  const n = time.length;
  const last = n - 1;
  const [lo, hi] = extent([...rs, 100], 0.06);
  const x = (i: number) => LEFT + ((width - LEFT - RIGHT) * i) / Math.max(last, 1);
  const y = scale([lo, hi], [HEIGHT - BOTTOM, TOP]);
  // A day without a value (a price that was not positive) breaks the line: the next one moves.
  const path = rs
    .map((v, i) =>
      v === null
        ? ''
        : `${i > 0 && rs[i - 1] !== null ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`,
    )
    .join('');
  const read = hover ?? last;
  const value = rs[read] ?? null;
  const fitted = trend[read] ?? null;
  const onMove = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const fraction = (event.clientX - box.left - LEFT) / Math.max(box.width - LEFT - RIGHT, 1);
    setHover(Math.min(Math.max(Math.round(fraction * last), 0), last));
  };
  const end = rs[last] ?? null;
  const summary =
    n === 0 || end === null
      ? `${label}: no day both have`
      : `${label}, 100 on ${time[0] ?? ''}: ${end.toFixed(1)} on ${time[last] ?? ''}`;

  return (
    <figure ref={ref} className={styles.figure}>
      <figcaption className={styles.readout}>
        {n > 0 &&
          `${time[read] ?? ''} · ${value === null ? '—' : value.toFixed(1)}` +
            ` (${signedPercent(value === null ? null : value / 100 - 1)} since ${time[0] ?? ''})` +
            ` · trend ${signedPercent(fitted)}`}
      </figcaption>
      <svg
        width={width}
        height={HEIGHT}
        viewBox={`0 0 ${String(width)} ${String(HEIGHT)}`}
        role="img"
        aria-label={summary}
        onPointerMove={onMove}
        onPointerLeave={() => {
          setHover(null);
        }}
      >
        {niceTicks(lo, hi, 5).map((t) => (
          <g key={t}>
            <line className={styles.grid} x1={LEFT} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
            <text className={`${styles.tick} ${styles.tickEnd}`} x={LEFT - 6} y={y(t) + 4}>
              {t}
            </text>
          </g>
        ))}
        <line className={styles.base} x1={LEFT} x2={width - RIGHT} y1={y(100)} y2={y(100)} />
        <path className={styles.line} d={path} />
        {n > 0 && (
          <>
            <text className={styles.tick} x={LEFT} y={HEIGHT - 6}>
              {time[0]}
            </text>
            <text className={`${styles.tick} ${styles.tickEnd}`} x={width - RIGHT} y={HEIGHT - 6}>
              {time[last]}
            </text>
          </>
        )}
        {hover !== null && value !== null && (
          <>
            <line
              className={styles.cursor}
              x1={x(hover)}
              x2={x(hover)}
              y1={TOP}
              y2={HEIGHT - BOTTOM}
            />
            <circle className={styles.dot} cx={x(hover)} cy={y(value)} r={4} />
          </>
        )}
      </svg>
    </figure>
  );
}
