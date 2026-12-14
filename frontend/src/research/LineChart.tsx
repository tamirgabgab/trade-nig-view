import { useState, type PointerEvent } from 'react';

import { format } from '../components/formatNumber.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import styles from './Research.module.css';
import { datesIn } from '../components/calendar.ts';

const LEFT = 48;
const RIGHT = 44;
const TOP = 10;
const BOTTOM = 22;
/** The least distance between two names at the lines' ends: a line of text. */
const NAME_GAP = 14;
/** An SVG coordinate to a tenth of a pixel (not a displayed number). */
const tenth = (v: number) => String(Math.round(v * 10) / 10);

export interface Line {
  /** Its name, written at the line's end and in the readout: identity is never colour alone. */
  name: string;
  values: readonly (number | null)[];
}

/**
 * Daily lines on one axis (the research pages' chart): the first solid in the accent colour, a
 * second one dashed, each named at its right end; a dashed level (100 for a relative strength, 0
 * for a correlation); a shaded band under them (NT5's average path, 10 to 90 %); and the day
 * under the pointer read out above the plot.
 */
export function LineChart({
  time,
  lines,
  label,
  level,
  domain,
  height = 260,
  readout,
  band,
}: {
  time: readonly string[];
  lines: readonly Line[];
  /** The chart's name for assistive technology, with what it shows in words. */
  label: string;
  /** A reference level drawn dashed across the plot. */
  level?: number;
  /** The value axis; the lines' own range (with the level) by default. */
  domain?: readonly [number, number];
  height?: number;
  /** The text above the plot for the day under the pointer (the last day without one). */
  readout: (index: number) => string;
  /** A shaded range, its low and high per point; a point without both is left out of it. */
  band?: { low: readonly (number | null)[]; high: readonly (number | null)[] };
}) {
  const [ref, width] = useChartWidth();
  const [hover, setHover] = useState<number | null>(null);
  const n = time.length;
  const last = n - 1;
  const all = [...lines.flatMap((l) => l.values), ...(band?.low ?? []), ...(band?.high ?? [])];
  const [lo, hi] = domain ?? extent(level === undefined ? all : [...all, level], 0.06);
  const x = (i: number) => LEFT + ((width - LEFT - RIGHT) * i) / Math.max(last, 1);
  const y = scale([lo, hi], [height - BOTTOM, TOP]);
  // A day without a value breaks the line: the next one moves.
  const path = (values: readonly (number | null)[]) =>
    values
      .map((v, i) =>
        v === null
          ? ''
          : `${i > 0 && values[i - 1] !== null ? 'L' : 'M'}${tenth(x(i))},${tenth(y(v))}`,
      )
      .join('');
  // The band's outline: along its highs, then back along its lows (points with both only).
  const banded =
    band === undefined
      ? []
      : time.flatMap((_, i) => {
          const [l, h] = [band.low[i] ?? null, band.high[i] ?? null];
          return l === null || h === null ? [] : [{ i, l, h }];
        });
  const area =
    banded.length < 2
      ? null
      : [
          ...banded.map((p) => [p.i, p.h] as const),
          ...banded.toReversed().map((p) => [p.i, p.l] as const),
        ]
          .map(([i, v], k) => `${k === 0 ? 'M' : 'L'}${tenth(x(i))},${tenth(y(v))}`)
          .join('') + 'Z';
  const onMove = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const fraction = (event.clientX - box.left - LEFT) / Math.max(box.width - LEFT - RIGHT, 1);
    setHover(Math.min(Math.max(Math.round(fraction * last), 0), last));
  };
  /** Where each line's name is written, at its last value; two names that would print on each
   *  other (both lines end together) are moved a line apart. */
  const ends = lines.map((l) => {
    const tail = l.values.findLast((v) => v !== null) ?? null;
    return tail === null ? null : y(tail) + 4;
  });
  const [a, b] = ends;
  if (a != null && b != null && Math.abs(a - b) < NAME_GAP) {
    const middle = (a + b) / 2;
    ends[0] = middle - NAME_GAP / 2;
    ends[1] = middle + NAME_GAP / 2;
  }

  return (
    <figure ref={ref} className={styles.figure}>
      <figcaption className={styles.readout}>{n > 0 && readout(hover ?? last)}</figcaption>
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${String(width)} ${String(height)}`}
        role="img"
        aria-label={label}
        onPointerMove={onMove}
        onPointerLeave={() => {
          setHover(null);
        }}
      >
        {niceTicks(lo, hi, 5).map((t) => (
          <g key={t}>
            <line className={styles.grid} x1={LEFT} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
            <text className={`${styles.tick} ${styles.tickEnd}`} x={LEFT - 6} y={y(t) + 4}>
              {format(t, Number.isInteger(t) ? 'count' : 'number')}
            </text>
          </g>
        ))}
        {area !== null && <path className={styles.band} d={area} />}
        {level !== undefined && (
          <line className={styles.base} x1={LEFT} x2={width - RIGHT} y1={y(level)} y2={y(level)} />
        )}
        {lines.map((line, k) => {
          const at = ends[k] ?? null;
          return (
            <g key={line.name}>
              <path className={k === 0 ? styles.line : styles.second} d={path(line.values)} />
              {lines.length > 1 && at !== null && (
                <text className={styles.tick} x={width - RIGHT + 4} y={at}>
                  {line.name}
                </text>
              )}
            </g>
          );
        })}
        {n > 0 && (
          <>
            <text className={styles.tick} x={LEFT} y={height - 6}>
              {datesIn(time[0] ?? '')}
            </text>
            <text className={`${styles.tick} ${styles.tickEnd}`} x={width - RIGHT} y={height - 6}>
              {datesIn(time[last] ?? '')}
            </text>
          </>
        )}
        {hover !== null && (
          <>
            <line
              className={styles.cursor}
              x1={x(hover)}
              x2={x(hover)}
              y1={TOP}
              y2={height - BOTTOM}
            />
            {lines.map((line) => {
              const v = line.values[hover] ?? null;
              return (
                v !== null && (
                  <circle key={line.name} className={styles.dot} cx={x(hover)} cy={y(v)} r={4} />
                )
              );
            })}
          </>
        )}
      </svg>
    </figure>
  );
}
