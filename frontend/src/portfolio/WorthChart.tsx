import { useMemo } from 'react';

import type { LedgerNetWorth } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../components/pageChart/usePageChart.ts';
import { axisRoom, nearestIndex, niceTicks, scale } from '../components/plotScale.ts';
import planner from '../planner/Planner.module.css';
import { dayOf } from '../planner/plannerCharts.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { YearAxis } from '../planner/YearAxis.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { bandsOf, GROUPS, inkOf, totalOn } from './worthView.ts';

const HEIGHT = 300;
const TOP = 12;
const BOTTOM = 24;
const RIGHT = 12;
const TICK_PX = 11;

const ils = (v: number) => money(v, 'ILS');
// eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
const px = (v: number) => v.toFixed(1);

/** What the net worth is made of, by day (DH4): what is owned stacked above 0, what is owed below
 *  it, and the net worth as a line. The day under the pointer is read out above. */
export function WorthChart({ worth }: { worth: LedgerNetWorth }) {
  const [box, width] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const { days, parts } = worth;
  const at = useMemo(() => days.map(dayOf), [days]);
  const bands = useMemo(() => bandsOf(parts, days.length), [parts, days]);
  const total = useMemo(() => days.map((_, i) => totalOn(worth, i)), [days, worth]);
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
    data: String(total.at(-1)),
    width,
    plot: (from, to) => ({
      left: axisRoom(axisOf(from, to).ticks.map(ils), TICK_PX * textScale),
      right: RIGHT,
      top: TOP,
      bottom: BOTTOM,
    }),
  });
  const { plot, x } = view;
  const { y, ticks } = axisOf(view.from, view.to);
  const line = (values: readonly number[]) =>
    values.map((v, i) => `${px(x(at[i] ?? 0))},${px(y(v))}`);
  const read = nearestIndex(at, view.hover ?? last);
  return (
    <ChartFrame
      figure={box}
      className={`${planner.histogram} ${styles.worthChart}`}
      title="What the net worth is made of"
      label={`Net worth by its parts: ${ils(total.at(-1) ?? 0)} on ${formatDay(days.at(-1) ?? '')}`}
      width={width}
      height={HEIGHT}
      plot={plot}
      view={view}
      cursor={view.hover === null ? null : x(at[read] ?? 0)}
      readout={[
        formatDay(days[read] ?? ''),
        `Net worth ${ils(total[read] ?? 0)}`,
        ...parts.flatMap((p) => {
          const v = p.values[read] ?? 0;
          return v === 0 ? [] : [`${GROUPS[p.group].name} ${ils(v)}`];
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
              <text className={planner.axisTick} x={plot.left - 6} y={y(t) + 4} textAnchor="end">
                {ils(t)}
              </text>
            </g>
          ))}
          <YearAxis view={view} width={width} y={HEIGHT - 6} />
        </>
      }
      footer={
        <div className={styles.key}>
          <span>
            <i className={styles.netKey} />
            Net worth
          </span>
          {parts.map((p) => (
            <span key={p.group}>
              <i style={{ background: inkOf(p.group) }} />
              {GROUPS[p.group].name}
            </span>
          ))}
        </div>
      }
    >
      {bands.map((band) => (
        <path
          key={band.group}
          data-part={band.group}
          className={styles.worthBand}
          style={{ fill: inkOf(band.group) }}
          d={`M${[...line(band.to), ...line(band.from).reverse()].join('L')}Z`}
        />
      ))}
      <path className={styles.worthNet} d={`M${line(total).join('L')}`} />
    </ChartFrame>
  );
}
