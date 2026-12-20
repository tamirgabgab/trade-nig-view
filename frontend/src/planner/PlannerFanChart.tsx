import type { FanResult } from '../api/planner.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { around, closest, usePageChart } from '../components/pageChart/usePageChart.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';
import { INKS, KEYS, yearTicks } from './plannerCharts.ts';
import styles from './Planner.module.css';
import { shekels, yearsNumber } from './plannerFormat.ts';
import { useChartWidth } from './useChartWidth.ts';

const TOP = 12;
const PLOT = 170;
const AXIS = 24;
const SIDE = 10;
const H = TOP + PLOT + AXIS;
/**
 * Every option's real net worth month by month across the realizations (TY8): the pair as its
 * P10 to P90 and P25 to P75 bands around the median, the other options as their median line. The
 * pointer reads the month nearest it; a drag zooms to a range of years.
 */
export function PlannerFanChart({
  fan,
  names,
  pair,
}: {
  fan: FanResult;
  /** Every option's name, A first. */
  names: readonly string[];
  /** The places of the pair, A = 0. */
  pair: readonly [number, number];
}) {
  const [box, W] = useChartWidth();
  const years = fan.months.map((m) => m / 12);
  const first = years[0] ?? 0;
  const last = Math.max(years.at(-1) ?? 1, first + 1e-9);
  const view = usePageChart({
    domain: [first, last],
    data: fan.bands.map((b) => String(b.p50.at(-1))).join('|'),
    width: W,
    plot: { left: SIDE, right: SIDE, top: TOP, bottom: AXIS },
  });
  const { plot, x: px } = view;
  const months = years.map((_, i) => i);
  const shown = around(months, (i) => years[i] ?? 0, view.from, view.to);
  const inPair = (o: number) => o === pair[0] || o === pair[1];
  const [low, high] = extent(
    fan.bands.flatMap((b, o) =>
      shown.flatMap((i) => (inPair(o) ? [b.p10[i] ?? 0, b.p90[i] ?? 0] : [b.p50[i] ?? 0])),
    ),
    0.06,
  );
  const py = scale([low, high], [TOP + PLOT, TOP]);
  // eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
  const at = (i: number, v: number) => `${px(years[i] ?? 0).toFixed(1)},${py(v).toFixed(1)}`;
  const line = (values: readonly number[]) => months.map((i) => at(i, values[i] ?? 0)).join(' ');
  const area = (lowest: readonly number[], highest: readonly number[]) =>
    [
      ...months.map((i) => at(i, highest[i] ?? 0)),
      ...months.toReversed().map((i) => at(i, lowest[i] ?? 0)),
    ].join(' ');
  const hover = closest(years, view.hover);
  const read = hover ?? months.length - 1;
  const said = (o: number) => {
    const b = fan.bands[o];
    if (b === undefined) return '';
    const median = `${names[o] ?? ''} ${shekels(b.p50[read])}`;
    return inPair(o) ? `${median} (${shekels(b.p25[read])} to ${shekels(b.p75[read])})` : median;
  };
  const order = fan.bands.map((_, o) => o).sort((p, q) => Number(inPair(p)) - Number(inPair(q)));
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title="Net worth by month, real"
      label={`Net worth by month, real: ${names.join(', ')}`}
      width={W}
      height={H}
      plot={plot}
      view={view}
      cursor={hover === null ? null : px(years[hover] ?? 0)}
      readout={`Year ${yearsNumber(years[read] ?? 0)} · ${[...pair, ...order.filter((o) => !inPair(o))].map(said).join(' · ')}`}
      axes={
        <>
          {niceTicks(low, high, 3)
            .filter((value) => py(value) > TOP + 8 && py(value) < TOP + PLOT - 8)
            .map((value) => (
              <g key={value} className={styles.grid}>
                <line x1={SIDE} x2={W - SIDE} y1={py(value)} y2={py(value)} />
                <text className={styles.axisTick} x={SIDE} y={py(value) - 4}>
                  {shekels(value)}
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
          {names.map((name, o) => (
            <span key={name} className={KEYS[o]}>
              {inPair(o) ? `${name}: median, P25 to P75, P10 to P90` : `${name}: median`}
            </span>
          ))}
        </div>
      }
    >
      {order.map((o) => {
        const b = fan.bands[o];
        if (b === undefined) return null;
        return (
          <g key={o} className={`${styles.marks} ${INKS[o] ?? ''}`}>
            {inPair(o) && (
              <>
                <polygon className={styles.outer} points={area(b.p10, b.p90)} />
                <polygon className={styles.inner} points={area(b.p25, b.p75)} />
              </>
            )}
            <polyline
              data-series={names[o]}
              className={inPair(o) ? undefined : styles.dashed}
              points={line(b.p50)}
            />
          </g>
        );
      })}
    </ChartFrame>
  );
}
