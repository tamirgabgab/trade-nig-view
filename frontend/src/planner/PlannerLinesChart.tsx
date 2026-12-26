import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { EdgeDates } from '../components/pageChart/EdgeDates.tsx';
import { around, usePageChart } from '../components/pageChart/usePageChart.ts';
import { axisRoom, extent, niceTicks, scale } from '../components/plotScale.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Planner.module.css';
import { shekels } from './plannerFormat.ts';
import { useChartWidth } from './useChartWidth.ts';
import { datesIn } from '../components/calendar.ts';

const H = 220;
/** The names at the lines' ends; narrower on a narrow chart, which keeps 130 px to plot. */
const RIGHT_MAX = 160;
const TOP = 12;
const AXIS = 24;
/** The text of the names and of the ticks at 100% (the roles small and caption, UX10). */
const NAME_PX = 12;
const TICK_PX = 11;
/** The least distance between two names at the lines' ends. */
const LINE_GAP = 14;
/** The least width that shows three amounts and their names on one line. */
const ONE_LINE = 680;
const DAY_MS = 86_400_000;

/** The lines' colours, by their place (each line is also named at its end and in the legend). */
const INKS = [styles.ink1, styles.ink2, styles.ink3];
const KEYS = [styles.key1, styles.key2, styles.key3];

interface Line {
  name: string;
  path: { date: string; value: number }[];
}

const dayOf = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / DAY_MS;

/**
 * Amounts (or shares, by `show`) along a plan, up to three lines on one axis, each named at its end. The
 * pointer reads them all on its day; a drag zooms to a range of days (UT6).
 */
export function PlannerLinesChart({
  title,
  lines,
  note,
  show = shekels,
}: {
  title: string;
  lines: Line[];
  note?: string;
  /** How a value is written, when the lines are not in shekels. */
  show?: (value: number) => string;
}) {
  const [box, W] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const names = axisRoom(
    lines.map((line) => line.name),
    NAME_PX * textScale,
  );
  const RIGHT = Math.max(Math.min(names, RIGHT_MAX, W - 130), 0);
  const all = lines.flatMap((line) => line.path);
  const days = all.map((p) => dayOf(p.date));
  const first = days.length > 0 ? Math.min(...days) : 0;
  const last = Math.max(...days, first + 1);
  /** The scale of the amounts over a range of days, and its ticks. */
  const axisOf = (from: number, to: number) => {
    const [low, high] = extent(
      lines.flatMap(({ path }) => around(path, (p) => dayOf(p.date), from, to).map((p) => p.value)),
      0.06,
    );
    const py = scale([low, high], [H - AXIS, TOP]);
    const ticks = niceTicks(low, high, 3).filter(
      (value) => py(value) > TOP + 8 && py(value) < H - AXIS - 8,
    );
    return { py, ticks };
  };
  const view = usePageChart({
    domain: [first, last],
    data: lines.map((line) => String(line.path.at(-1)?.value)).join('|'),
    width: W,
    // The left axis as wide as its widest label (UT1): no line runs through one.
    plot: (from, to) => ({
      left: axisRoom(axisOf(from, to).ticks.map(show), TICK_PX * textScale),
      right: RIGHT,
      top: TOP,
      bottom: AXIS,
    }),
  });
  if (all.length === 0) return null;
  const { plot, x: px } = view;
  const { py, ticks } = axisOf(view.from, view.to);
  const firstYear = new Date(view.from * DAY_MS).getUTCFullYear();
  const lastYear = new Date(view.to * DAY_MS).getUTCFullYear();
  const years = niceTicks(firstYear, lastYear, Math.max(2, Math.round(W / 110))).filter(
    (year) => Number.isInteger(year) && dayOf(`${String(year)}-01-01`) >= view.from,
  );
  /** A path's point in effect on a day (its first before the path starts). */
  const on = ({ path }: Line, day: number) => path.findLast((p) => dayOf(p.date) <= day) ?? path[0];
  // The names at the lines' ends shown, pushed apart where they end close together.
  const ends = lines
    .map((line): [string, number] => [
      line.name,
      Math.min(Math.max(py(on(line, view.to)?.value ?? 0), TOP), H - AXIS),
    ])
    .sort((p, q) => p[1] - q[1]);
  for (let pass = 0; pass < 10; pass++) {
    for (const [i, lower] of ends.entries()) {
      const upper = ends[i - 1];
      if (upper === undefined || lower[1] - upper[1] >= LINE_GAP) continue;
      const middle = (upper[1] + lower[1]) / 2;
      upper[1] = middle - LINE_GAP / 2;
      lower[1] = middle + LINE_GAP / 2;
    }
  }
  const day = view.hover ?? last;
  const read = lines.map((line) => [line.name, on(line, day)] as const);
  return (
    <ChartFrame
      figure={box}
      // Three amounts are longer than a narrow line: two, always, so the plot never moves.
      className={`${styles.histogram} ${lines.length > 2 && W < ONE_LINE ? styles.twoLines : ''}`}
      title={title}
      label={`${title}: ${new Intl.ListFormat('en-GB').format(lines.map((line) => line.name))}`}
      width={W}
      height={H}
      plot={plot}
      view={view}
      cursor={view.hover === null ? null : px(view.hover)}
      readout={`${datesIn(read[0]?.[1]?.date ?? '')} · ${read
        .map(([name, p]) => `${name} ${show(p?.value ?? 0)}`)
        .join(' · ')}`}
      axes={
        <>
          <line
            className={styles.baseline}
            x1={plot.left}
            x2={W - RIGHT}
            y1={H - AXIS}
            y2={H - AXIS}
          />
          {ticks.map((value) => (
            <g key={value} className={styles.grid}>
              <line x1={plot.left} x2={W - RIGHT} y1={py(value)} y2={py(value)} />
              <text
                className={styles.axisTick}
                x={plot.left - 4}
                y={py(value) + 4}
                textAnchor="end"
              >
                {show(value)}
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
        <>
          <div className={styles.legend}>
            {lines.map(({ name }, i) => (
              <span key={name} className={KEYS[i]}>
                {name}
              </span>
            ))}
          </div>
          {note !== undefined && <p className={styles.note}>{note}</p>}
        </>
      }
    >
      {lines.map(({ name, path }, i) => (
        <g key={name} className={`${styles.marks} ${INKS[i]}`}>
          <polyline
            data-series={name}
            points={path
              // eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
              .map((p) => `${px(dayOf(p.date)).toFixed(1)},${py(p.value).toFixed(1)}`)
              .join(' ')}
          >
            <title>{`${name}: ${show(path.at(-1)?.value ?? 0)} on ${datesIn(path.at(-1)?.date ?? '')}`}</title>
          </polyline>
        </g>
      ))}
    </ChartFrame>
  );
}
