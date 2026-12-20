import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { closest, usePageChart } from '../components/pageChart/usePageChart.ts';
import { scale } from '../components/plotScale.ts';
import { INKS, KEYS, yearTicks } from './plannerCharts.ts';
import styles from './Planner.module.css';
import { percent, yearsNumber } from './plannerFormat.ts';
import { useChartWidth } from './useChartWidth.ts';

const TOP = 12;
const PLOT = 110;
const AXIS = 24;
const SIDE = 10;
const H = TOP + PLOT + AXIS;

export interface OddsLine {
  name: string;
  /** A probability on each month. */
  values: readonly number[];
  /** The option's place, A = 0: its colour. */
  ink: number;
  dashed?: boolean;
}

/**
 * Probabilities month by month on one scale from 0 to 1 (TY8): P(A > B) as if the plan ended
 * that month, and with three or four options each option's P(best). The pointer reads the month
 * nearest it; a drag zooms to a range of years.
 */
export function PlannerOddsChart({
  title,
  months,
  lines,
}: {
  title: string;
  months: readonly number[];
  lines: readonly OddsLine[];
}) {
  const [box, W] = useChartWidth();
  const years = months.map((m) => m / 12);
  const first = years[0] ?? 0;
  const view = usePageChart({
    domain: [first, Math.max(years.at(-1) ?? 1, first + 1e-9)],
    data: lines.map((l) => String(l.values.at(-1))).join('|'),
    width: W,
    plot: { left: SIDE, right: SIDE, top: TOP, bottom: AXIS },
  });
  const { plot, x: px } = view;
  const py = scale([0, 1], [TOP + PLOT, TOP]);
  const hover = closest(years, view.hover);
  const read = hover ?? years.length - 1;
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title={title}
      label={`${title}: ${lines.map((l) => l.name).join(', ')}`}
      width={W}
      height={H}
      plot={plot}
      view={view}
      cursor={hover === null ? null : px(years[hover] ?? 0)}
      readout={`Year ${yearsNumber(years[read] ?? 0)} · ${lines
        .map((l) => `${l.name} ${percent(l.values[read])}`)
        .join(' · ')}`}
      axes={
        <>
          {[0.25, 0.5, 0.75, 1].map((value) => (
            <g key={value} className={value === 0.5 ? styles.marker : styles.grid}>
              <line x1={SIDE} x2={W - SIDE} y1={py(value)} y2={py(value)} />
              <text className={styles.axisTick} x={SIDE} y={py(value) - 4}>
                {percent(value)}
              </text>
            </g>
          ))}
          <line
            className={styles.baseline}
            x1={SIDE}
            x2={W - SIDE}
            y1={TOP + PLOT}
            y2={TOP + PLOT}
          />
          {yearTicks(view.from, view.to, view.zoomed).map((year) => (
            <text
              key={year}
              className={styles.axisTick}
              x={px(year)}
              y={H - 7}
              textAnchor={year <= view.from ? 'start' : year >= view.to ? 'end' : 'middle'}
            >
              {`Year ${yearsNumber(year)}`}
            </text>
          ))}
        </>
      }
      footer={
        <div className={styles.legend}>
          {lines.map((l) => (
            <span key={l.name} className={KEYS[l.ink]}>
              {l.name}
            </span>
          ))}
        </div>
      }
    >
      {lines.map((l) => (
        <g key={l.name} className={`${styles.marks} ${INKS[l.ink] ?? ''}`}>
          <polyline
            data-series={l.name}
            className={l.dashed === true ? styles.dashed : undefined}
            points={years
              // eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
              .map((year, i) => `${px(year).toFixed(1)},${py(l.values[i] ?? 0).toFixed(1)}`)
              .join(' ')}
          />
        </g>
      ))}
    </ChartFrame>
  );
}
