import type { ScenarioResult } from '../api/planner.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { EdgeDates } from '../components/pageChart/EdgeDates.tsx';
import { around, usePageChart } from '../components/pageChart/usePageChart.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';
import styles from './Planner.module.css';
import { shekels } from './plannerFormat.ts';
import { useChartWidth } from './useChartWidth.ts';
import { datesIn } from '../components/calendar.ts';

const H = 220;
const LEFT = 10;
/** The names at the lines' ends; narrower on a narrow chart, which keeps 130 px to plot. */
const RIGHT_MAX = 160;
const TOP = 12;
const AXIS = 24;
/** The least distance between the two names at the lines' ends. */
const LINE_GAP = 14;
const DAY_MS = 86_400_000;

type Path = ScenarioResult['paths']['x'];

const dayOf = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / DAY_MS;

/**
 * Each option's net worth along the plan as it runs (its apartment's value less the loan, plus
 * its account's market value; before any exit cost or tax), next to the lead chart's what-if
 * exits: for two market accounts, their two paths. The pointer reads both on its day; a drag
 * zooms to a range of days (UT6).
 */
export function PlannerWorthChart({
  paths,
  names,
}: {
  paths: ScenarioResult['paths'];
  names: [string, string];
}) {
  const [box, W] = useChartWidth();
  const RIGHT = Math.max(Math.min(RIGHT_MAX, W - 130), 0);
  const series: [Path, string, string | undefined][] = [
    [paths.x, names[0], styles.lineX],
    [paths.y, names[1], styles.lineY],
  ];
  const all = [...paths.x, ...paths.y];
  const days = all.map((p) => dayOf(p.date));
  const first = days.length > 0 ? Math.min(...days) : 0;
  const last = Math.max(...days, first + 1);
  const view = usePageChart({
    domain: [first, last],
    data: `${String(paths.x.at(-1)?.worth)}|${String(paths.y.at(-1)?.worth)}`,
    width: W,
    plot: { left: LEFT, right: RIGHT, top: TOP, bottom: AXIS },
  });
  if (all.length === 0) return null;
  const { plot, x: px } = view;
  const [low, high] = extent(
    series.flatMap(([path]) =>
      around(path, (p) => dayOf(p.date), view.from, view.to).map((p) => p.worth),
    ),
    0.06,
  );
  const py = scale([low, high], [H - AXIS, TOP]);
  const firstYear = new Date(view.from * DAY_MS).getUTCFullYear();
  const lastYear = new Date(view.to * DAY_MS).getUTCFullYear();
  const years = niceTicks(firstYear, lastYear, Math.max(2, Math.round(W / 110))).filter(
    (year) => Number.isInteger(year) && dayOf(`${String(year)}-01-01`) >= view.from,
  );
  /** A path's point in effect on a day (its first before the path starts). */
  const on = (path: Path, day: number) => path.findLast((p) => dayOf(p.date) <= day) ?? path[0];
  // The names at the lines' ends shown, pushed apart when the two end close together.
  const ends = series
    .map(([path, name]): [string, number] => [
      name,
      Math.min(Math.max(py(on(path, view.to)?.worth ?? 0), TOP), H - AXIS),
    ])
    .sort((p, q) => p[1] - q[1]);
  const [upper, lower] = ends;
  if (upper !== undefined && lower !== undefined && lower[1] - upper[1] < LINE_GAP) {
    const middle = (upper[1] + lower[1]) / 2;
    upper[1] = middle - LINE_GAP / 2;
    lower[1] = middle + LINE_GAP / 2;
  }
  const day = view.hover ?? last;
  const read = series.map(([path, name]) => [name, on(path, day)] as const);
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title="Net worth along the plan"
      label={`Net worth along the plan: ${names[0]} and ${names[1]}`}
      width={W}
      height={H}
      plot={plot}
      view={view}
      cursor={view.hover === null ? null : px(view.hover)}
      readout={`${datesIn(read[0]?.[1]?.date ?? '')} · ${read
        .map(([name, p]) => `${name} ${shekels(p?.worth ?? 0)}`)
        .join(' · ')}`}
      axes={
        <>
          <line className={styles.baseline} x1={LEFT} x2={W - RIGHT} y1={H - AXIS} y2={H - AXIS} />
          {niceTicks(low, high, 3)
            .filter((value) => py(value) > TOP + 8 && py(value) < H - AXIS - 8)
            .map((value) => (
              <g key={value} className={styles.grid}>
                <line x1={LEFT} x2={W - RIGHT} y1={py(value)} y2={py(value)} />
                <text className={styles.axisTick} x={LEFT} y={py(value) - 4}>
                  {shekels(value)}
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
          {ends.map(([name, y]) => (
            <text key={name} className={styles.seriesName} x={W - RIGHT + 8} y={y + 4}>
              {name}
            </text>
          ))}
        </>
      }
      footer={
        <div className={styles.legend}>
          <span className={styles.keyLineX}>{names[0]}</span>
          <span className={styles.keyLineY}>{names[1]}</span>
        </div>
      }
    >
      {series.map(([path, name, line]) => (
        <g key={name} className={line}>
          <polyline
            data-series={name}
            points={path
              // eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
              .map((p) => `${px(dayOf(p.date)).toFixed(1)},${py(p.worth).toFixed(1)}`)
              .join(' ')}
          >
            <title>{`${name}: ${shekels(path.at(-1)?.worth ?? 0)} on ${datesIn(path.at(-1)?.date ?? '')}`}</title>
          </polyline>
        </g>
      ))}
    </ChartFrame>
  );
}
