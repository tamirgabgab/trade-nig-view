import { useState } from 'react';

import type { MacroHistory } from '../api/markets.ts';
import { formatDay } from '../components/calendar.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import styles from './Markets.module.css';

const H = 132;
const TOP = 8;
const AXIS = 20;
const LEFT = 4;
const RIGHT = 4;
const DAY_MS = 86_400_000;

const dayOf = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / DAY_MS;

/** A monthly value is of its month ('MM/YYYY'); any other of its day. */
function macroWhen(series: MacroHistory, date: string) {
  return series.shape === 'monthly' ? formatDay(date).slice(3) : formatDay(date);
}

function macroAmount(series: MacroHistory, value: number) {
  return series.unit === '%' ? `${value.toFixed(2)}%` : `${value.toFixed(3)} ${series.unit}`;
}

/**
 * One series of Israel's macro history on a small SVG chart (M2): a step line for a rate in
 * effect until the next decision (held to `end`), a line for the others; the pointer reads the
 * nearest point. Zero is marked when the series crosses it.
 */
export function MacroChart({
  series,
  start,
  end,
}: {
  series: MacroHistory;
  start: string;
  end: string;
}) {
  const [box, W] = useChartWidth();
  const [hover, setHover] = useState<number | null>(null);
  const points = series.points;
  const last = points.at(-1);
  if (last === undefined) return null;
  const first = dayOf(start);
  const final = Math.max(dayOf(end), first + 1);
  const px = scale([first, final], [LEFT, W - RIGHT]);
  const [low, high] = extent(
    points.map((p) => p.value),
    0.08,
  );
  const py = scale([low, high], [H - AXIS, TOP]);
  const xy = points.map((p) => [px(dayOf(p.date)), py(p.value)] as const);
  const line =
    series.shape === 'steps'
      ? xy
          .flatMap(([x, y], i) => {
            const next = xy[i + 1]?.[0] ?? px(final);
            return [`${x.toFixed(1)},${y.toFixed(1)}`, `${next.toFixed(1)},${y.toFixed(1)}`];
          })
          .join(' ')
      : xy.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
  const firstYear = new Date(first * DAY_MS).getUTCFullYear();
  const lastYear = new Date(final * DAY_MS).getUTCFullYear();
  const years = niceTicks(firstYear, lastYear, Math.max(2, Math.round(W / 90))).filter(
    (year) => Number.isInteger(year) && dayOf(`${String(year)}-01-01`) >= first,
  );
  const shown = hover === null ? null : (points[hover] ?? null);
  const pick = (clientX: number, rect: DOMRect) => {
    const day = first + ((clientX - rect.left) / rect.width) * (final - first);
    // The last point on or before that day: a step is in effect until the next one.
    let index = 0;
    for (let i = 0; i < points.length; i += 1) {
      const point = points[i];
      if (point !== undefined && dayOf(point.date) <= day) index = i;
    }
    setHover(index);
  };
  return (
    <figure className={styles.macroChart} ref={box}>
      <figcaption className={styles.macroHead}>
        <span className={styles.macroName}>{series.name}</span>
        <span className={styles.macroRead}>
          {shown === null
            ? `${macroAmount(series, last.value)} (${macroWhen(series, last.date)})`
            : `${macroAmount(series, shown.value)} (${macroWhen(series, shown.date)})`}
        </span>
      </figcaption>
      <svg
        viewBox={`0 0 ${String(W)} ${String(H)}`}
        role="img"
        aria-label={`${series.name}: ${macroAmount(series, last.value)} on ${macroWhen(series, last.date)}`}
        onPointerMove={(event) => {
          pick(event.clientX, event.currentTarget.getBoundingClientRect());
        }}
        onPointerLeave={() => {
          setHover(null);
        }}
      >
        <line className={styles.macroAxis} x1={LEFT} x2={W - RIGHT} y1={H - AXIS} y2={H - AXIS} />
        {low < 0 && high > 0 && (
          <line className={styles.macroZero} x1={LEFT} x2={W - RIGHT} y1={py(0)} y2={py(0)} />
        )}
        {niceTicks(low, high, 3)
          .filter((value) => py(value) > TOP + 6 && py(value) < H - AXIS - 6)
          .map((value) => (
            <text key={value} className={styles.macroTick} x={LEFT} y={py(value) - 3}>
              {value}
            </text>
          ))}
        {years.map((year) => (
          <text
            key={year}
            className={styles.macroTick}
            x={px(dayOf(`${String(year)}-01-01`))}
            y={H - 5}
            textAnchor="middle"
          >
            {year}
          </text>
        ))}
        <polyline className={styles.macroLine} points={line} />
        {shown !== null && (
          <circle
            className={styles.macroDot}
            cx={px(dayOf(shown.date))}
            cy={py(shown.value)}
            r={3}
          />
        )}
      </svg>
      <p className={styles.meta}>
        {series.note}
        {series.stale && ' (the last refresh failed)'}
      </p>
    </figure>
  );
}
