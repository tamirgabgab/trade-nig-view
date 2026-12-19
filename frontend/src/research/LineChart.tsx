import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { nearest, usePageChart } from '../components/pageChart/usePageChart.ts';
import { format } from '../components/formatNumber.ts';
import { axisRoom, extent, niceTicks, scale } from '../components/plotScale.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Research.module.css';
import { datesIn } from '../components/calendar.ts';

const RIGHT = 44;
const TOP = 10;
const BOTTOM = 22;
/** The ticks' font, `--text-caption`, before the text scale. */
const TICK_PX = 11;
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
 * under the pointer read out above the plot. A drag zooms to a range of days (UT6) and the value
 * axis fits the days shown.
 */
export function LineChart({
  time,
  lines,
  label,
  title,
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
  /** Its short name: the PNG's title and file, and its buttons' names. */
  title: string;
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
  const textScale = useSettingsStore((s) => s.textScale);
  const n = time.length;
  const last = Math.max(n - 1, 0);
  /** The value axis of the days from `from` to `to` (with the day either side, whose segments
   *  cross into the window); the level stays in it until a zoom. */
  const axisOf = (from: number, to: number) => {
    const shown = (values: readonly (number | null)[]) =>
      values.filter((_, i) => i >= Math.floor(from) && i <= Math.ceil(to));
    const all = [...lines, ...(band ? [{ values: band.low }, { values: band.high }] : [])].flatMap(
      (l) => shown(l.values),
    );
    const whole = from <= 0 && to >= last;
    const [lo, hi] = domain ?? extent(level === undefined || !whole ? all : [...all, level], 0.06);
    const ticks = niceTicks(lo, hi, 5).map((t) => ({
      t,
      text: format(t, Number.isInteger(t) ? 'count' : 'number'),
    }));
    return { lo, hi, ticks };
  };
  const view = usePageChart({
    domain: [0, last],
    data: `${time[0] ?? ''}|${lines.map((l) => String(l.values.findLast((v) => v !== null))).join()}`,
    width,
    plot: (from, to) => ({
      left: axisRoom(
        axisOf(from, to).ticks.map((k) => k.text),
        TICK_PX * textScale,
      ),
      right: RIGHT,
      top: TOP,
      bottom: BOTTOM,
    }),
  });
  const { plot, x } = view;
  const { lo, hi, ticks } = axisOf(view.from, view.to);
  const y = scale([lo, hi], [height - BOTTOM, TOP]);
  const hover = nearest(view.hover, n);
  const [first, end] = [nearest(Math.ceil(view.from), n), nearest(Math.floor(view.to), n)];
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
  /** Where each line's name is written, at its last value shown (inside the plot); two names
   *  that would print on each other (both lines end together) are moved a line apart. */
  const ends = lines.map((l) => {
    const tail = l.values.slice(0, (end ?? -1) + 1).findLast((v) => v !== null) ?? null;
    return tail === null ? null : Math.min(Math.max(y(tail), TOP), height - BOTTOM) + 4;
  });
  const [a, b] = ends;
  if (a != null && b != null && Math.abs(a - b) < NAME_GAP) {
    const middle = (a + b) / 2;
    ends[0] = middle - NAME_GAP / 2;
    ends[1] = middle + NAME_GAP / 2;
  }

  return (
    <ChartFrame
      figure={ref}
      className={styles.figure}
      title={title}
      label={label}
      width={width}
      height={height}
      plot={plot}
      view={view}
      cursor={hover === null ? null : x(hover)}
      readout={n > 0 && readout(hover ?? last)}
      axes={
        <>
          {ticks.map(({ t, text }) => (
            <g key={t}>
              <line className={styles.grid} x1={plot.left} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
              <text className={`${styles.tick} ${styles.tickEnd}`} x={plot.left - 6} y={y(t) + 4}>
                {text}
              </text>
            </g>
          ))}
          {lines.length > 1 &&
            lines.map((line, k) => {
              const at = ends[k] ?? null;
              return (
                at !== null && (
                  <text key={line.name} className={styles.tick} x={width - RIGHT + 4} y={at}>
                    {line.name}
                  </text>
                )
              );
            })}
          {first !== null && end !== null && (
            <>
              <text className={styles.tick} x={plot.left} y={height - 6}>
                {datesIn(time[first] ?? '')}
              </text>
              <text className={`${styles.tick} ${styles.tickEnd}`} x={width - RIGHT} y={height - 6}>
                {datesIn(time[end] ?? '')}
              </text>
            </>
          )}
        </>
      }
    >
      {area !== null && <path className={styles.band} d={area} />}
      {level !== undefined && (
        <line
          className={styles.base}
          x1={plot.left}
          x2={width - RIGHT}
          y1={y(level)}
          y2={y(level)}
        />
      )}
      {lines.map((line, k) => (
        <path
          key={line.name}
          className={k === 0 ? styles.line : styles.second}
          data-series={line.name}
          d={path(line.values)}
        />
      ))}
      {hover !== null &&
        lines.map((line) => {
          const v = line.values[hover] ?? null;
          return (
            v !== null && (
              <circle
                key={line.name}
                className={styles.dot}
                data-png="skip"
                cx={x(hover)}
                cy={y(v)}
                r={4}
              />
            )
          );
        })}
    </ChartFrame>
  );
}
