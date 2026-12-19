import type { RatesPoint } from '../api/planner.ts';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { EdgeDates } from '../components/pageChart/EdgeDates.tsx';
import { around, usePageChart } from '../components/pageChart/usePageChart.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';
import styles from './Planner.module.css';
import { useChartWidth } from './useChartWidth.ts';

const H = 160;
const LEFT = 10;
const RIGHT = 10;
const TOP = 12;
const AXIS = 24;
const DAY_MS = 86_400_000;

const dayOf = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / DAY_MS;
// eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
const point = (x: number, y: number) => `${x.toFixed(1)},${y.toFixed(1)}`;

/** What a chart draws: the scenario's value and history's of each point. */
const SERIES = {
  rate: {
    title: 'Bank of Israel rate %',
    of: (p: RatesPoint): [number, number | null] => [p.rate_pct, p.history_rate_pct],
    text: (v: number) => format(v, 'percent'),
  },
  cpi: {
    title: 'CPI, 100 on the first day',
    of: (p: RatesPoint): [number, number | null] => [p.cpi, p.history_cpi],
    text: (v: number) => format(v, 'number'),
  },
};

/**
 * A rate and inflation scenario's path beside history's over the comparison's dates (M3): the
 * Bank of Israel rate (a step a month: a level holds until the next) or the CPI. History stops
 * where its data does. The pointer reads both on its day; a drag zooms to a range of days (UT6).
 */
export function PlannerRatesChart({
  points,
  series,
}: {
  points: RatesPoint[];
  series: keyof typeof SERIES;
}) {
  const [box, W] = useChartWidth();
  const { title, of, text } = SERIES[series];
  const first = points[0];
  const final = points.at(-1);
  const start = first === undefined ? 0 : dayOf(first.date);
  const end = Math.max(final === undefined ? 0 : dayOf(final.date), start + 1);
  const view = usePageChart({
    domain: [start, end],
    data: `${series}|${String(final?.rate_pct)}|${String(final?.cpi)}`,
    width: W,
    plot: { left: LEFT, right: RIGHT, top: TOP, bottom: AXIS },
  });
  if (first === undefined || final === undefined) return null;
  const { plot, x: px } = view;
  const values = around(points, (p) => dayOf(p.date), view.from, view.to).flatMap((p) =>
    of(p).filter((v): v is number => v !== null),
  );
  const [low, high] = extent(values, 0.08);
  const py = scale([low, high], [H - AXIS, TOP]);
  const line = (pick: (p: RatesPoint) => number | null) => {
    const known = points.filter((p) => pick(p) !== null);
    return known
      .flatMap((p, i) => {
        const [x, y] = [px(dayOf(p.date)), py(pick(p) ?? 0)];
        const next = known[i + 1];
        // A rate holds until the next month: a step; the CPI moves along the month: a line.
        return series === 'rate' && next !== undefined
          ? [point(x, y), point(px(dayOf(next.date)), y)]
          : [point(x, y)];
      })
      .join(' ');
  };
  const years = niceTicks(
    new Date(view.from * DAY_MS).getUTCFullYear(),
    new Date(view.to * DAY_MS).getUTCFullYear(),
    Math.max(2, Math.round(W / 110)),
  ).filter((year) => Number.isInteger(year) && dayOf(`${String(year)}-01-01`) >= view.from);
  const [scenarioEnd, historyEnd] = of(final);
  const history = points.some((p) => of(p)[1] !== null);
  const read = points.findLast((p) => dayOf(p.date) <= (view.hover ?? end)) ?? first;
  const [scenarioAt, historyAt] = of(read);
  return (
    <div className={styles.histogram}>
      <p className={styles.chartTitle}>{title}</p>
      <ChartFrame
        figure={box}
        title={title}
        label={`${title}: the scenario ${text(scenarioEnd)} on ${datesIn(final.date)}${historyEnd === null ? '' : `, history ${text(historyEnd)}`}`}
        width={W}
        height={H}
        plot={plot}
        view={view}
        cursor={view.hover === null ? null : px(view.hover)}
        readout={
          `${datesIn(read.date)} · The scenario ${text(scenarioAt)}` +
          (historyAt === null ? '' : ` · History ${text(historyAt)}`)
        }
        axes={
          <>
            <line
              className={styles.baseline}
              x1={LEFT}
              x2={W - RIGHT}
              y1={H - AXIS}
              y2={H - AXIS}
            />
            {niceTicks(low, high, 3)
              .filter((value) => py(value) > TOP + 8 && py(value) < H - AXIS - 8)
              .map((value) => (
                <g key={value} className={styles.grid}>
                  <line x1={LEFT} x2={W - RIGHT} y1={py(value)} y2={py(value)} />
                  <text className={styles.axisTick} x={LEFT} y={py(value) - 4}>
                    {format(value, 'number')}
                  </text>
                </g>
              ))}
            {years.map((year) => (
              <text
                key={year}
                className={styles.axisTick}
                x={px(dayOf(`${String(year)}-01-01`))}
                y={H - 7}
                textAnchor="middle"
              >
                {year}
              </text>
            ))}
            {view.zoomed && years.length < 2 && (
              <EdgeDates view={view} right={W - RIGHT} y={H - 7} className={styles.axisTick} />
            )}
          </>
        }
        footer={
          <div className={styles.legend}>
            <span className={styles.keyLineX}>The scenario</span>
            {history && <span className={styles.keyYForced}>History</span>}
          </div>
        }
      >
        {history && (
          <g className={styles.lineYForced}>
            <polyline data-series="History" points={line((p) => of(p)[1])} />
          </g>
        )}
        <g className={styles.lineX}>
          <polyline data-series="The scenario" points={line((p) => of(p)[0])} />
        </g>
      </ChartFrame>
    </div>
  );
}
