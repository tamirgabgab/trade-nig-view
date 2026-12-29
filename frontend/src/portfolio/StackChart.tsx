import { useMemo } from 'react';

import { formatDay } from '../components/calendar.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../components/pageChart/usePageChart.ts';
import { axisRoom, nearestIndex, niceTicks, scale } from '../components/plotScale.ts';
import planner from '../planner/Planner.module.css';
import { dayOf } from '../planner/plannerCharts.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { YearAxis } from '../planner/YearAxis.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Portfolio.module.css';
import { bandsOf, type StackPart } from './stack.ts';

const HEIGHT = 300;
const TOP = 12;
const BOTTOM = 24;
const RIGHT = 12;
const TICK_PX = 11;

// eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
const px = (v: number) => v.toFixed(1);

/** Parts by day, one on the other from 0: what is owned up, what is owed down (DH4, DH5), with
 *  `line` over them (their sum). The day under the pointer is read out above. */
export function StackChart({
  title,
  label,
  days,
  parts,
  line: over,
  text,
}: {
  /** Its short name: the PNG's title and file, and its buttons' names. */
  title: string;
  /** What it shows in words, for assistive technology. */
  label: string;
  days: readonly string[];
  parts: readonly StackPart[];
  line?: { name: string; values: readonly number[] };
  /** An amount of the axis and of the readout. */
  text: (value: number) => string;
}) {
  const [box, width] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const at = useMemo(() => days.map(dayOf), [days]);
  const bands = useMemo(() => bandsOf(parts, days.length), [parts, days]);
  const first = at[0] ?? 0;
  const last = Math.max(at.at(-1) ?? 0, first + 1);
  /** The axis over the days shown. It always has 0, which the parts stand on. */
  const axisOf = (from: number, to: number) => {
    let [low, high] = [0, 0];
    at.forEach((d, i) => {
      if (d < from - 1 || d > to + 1) return;
      for (const band of bands) {
        low = Math.min(low, band.to[i] ?? 0);
        high = Math.max(high, band.to[i] ?? 0);
      }
    });
    const room = (high - low || 1) * 0.04;
    const y = scale([low < 0 ? low - room : 0, high + room], [HEIGHT - BOTTOM, TOP]);
    return { y, ticks: niceTicks(low, high, 5) };
  };
  const view = usePageChart({
    domain: [first, last],
    data: label,
    width,
    plot: (from, to) => ({
      left: axisRoom(axisOf(from, to).ticks.map(text), TICK_PX * textScale),
      right: RIGHT,
      top: TOP,
      bottom: BOTTOM,
    }),
  });
  const { plot, x } = view;
  const { y, ticks } = axisOf(view.from, view.to);
  const points = (values: readonly number[]) =>
    values.map((v, i) => `${px(x(at[i] ?? 0))},${px(y(v))}`);
  const read = nearestIndex(at, view.hover ?? last);
  return (
    <ChartFrame
      figure={box}
      className={`${planner.histogram} ${styles.wideChart}`}
      title={title}
      label={label}
      width={width}
      height={HEIGHT}
      plot={plot}
      view={view}
      cursor={view.hover === null ? null : x(at[read] ?? 0)}
      readout={[
        formatDay(days[read] ?? ''),
        ...(over === undefined ? [] : [`${over.name} ${text(over.values[read] ?? 0)}`]),
        ...parts.flatMap((p) => {
          const v = p.values[read] ?? 0;
          return v === 0 ? [] : [`${p.name} ${text(v)}`];
        }),
      ].join(' · ')}
      axes={
        <>
          {ticks.map((t) => (
            <g key={t}>
              <line
                className={t === 0 ? styles.zero : styles.grid}
                x1={plot.left}
                x2={width - RIGHT}
                y1={y(t)}
                y2={y(t)}
              />
              <text className={planner.axisTick} x={plot.left - 4} y={y(t) + 4} textAnchor="end">
                {text(t)}
              </text>
            </g>
          ))}
          <YearAxis view={view} width={width} y={HEIGHT - 6} />
        </>
      }
      footer={
        <div className={styles.key}>
          {over !== undefined && (
            <span>
              <i className={styles.lineKey} />
              {over.name}
            </span>
          )}
          {parts.map((p) => (
            <span key={p.name}>
              <i style={{ background: p.ink }} />
              {p.name}
            </span>
          ))}
        </div>
      }
    >
      {bands.map((band, k) => (
        <path
          key={parts[k]?.name}
          data-series={parts[k]?.name}
          data-filled
          className={styles.band}
          style={{ fill: parts[k]?.ink }}
          d={`M${[...points(band.to), ...points(band.from).reverse()].join('L')}Z`}
        />
      ))}
      {over !== undefined && (
        <path
          className={styles.overLine}
          data-series={over.name}
          d={`M${points(over.values).join('L')}`}
        />
      )}
    </ChartFrame>
  );
}
