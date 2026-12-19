import type { MacroHistory } from '../api/markets.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../components/pageChart/usePageChart.ts';
import { axisRoom, extent, niceTicks, scale } from '../components/plotScale.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Markets.module.css';

const H = 132;
const TOP = 8;
const AXIS = 20;
const RIGHT = 4;
/** The ticks' font, `--text-caption`, before the text scale. */
const TICK_PX = 11;
const DAY_MS = 86_400_000;

const dayOf = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / DAY_MS;
const isoOf = (day: number) => new Date(Math.round(day) * DAY_MS).toISOString().slice(0, 10);
/** An SVG point to a tenth of a unit (not a displayed number). */
const at = (x: number, y: number) =>
  `${String(Math.round(x * 10) / 10)},${String(Math.round(y * 10) / 10)}`;

/** A monthly value is of its month ('MM/YYYY'); any other of its day. */
function macroWhen(series: MacroHistory, date: string) {
  return series.shape === 'monthly' ? formatDay(date).slice(3) : formatDay(date);
}

/** A percent as one; the official ₪/$ rate with the `fx` kind's digits; any other a number. */
function macroAmount(series: MacroHistory, value: number) {
  if (series.unit === '%') return format(value, 'percent');
  return `${format(value, series.id === 'usd_ils_boi' ? 'fx' : 'number')} ${series.unit}`;
}

/**
 * One series of Israel's macro history on a small SVG chart (M2): a step line for a rate in
 * effect until the next decision (held to `end`), a line for the others; the pointer reads the
 * point in effect on its day. Zero is marked when the series crosses it. A drag zooms to a range
 * of days (UT6) and the value axis fits the points in effect in it.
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
  const textScale = useSettingsStore((s) => s.textScale);
  const points = series.points;
  const first = dayOf(start);
  const final = Math.max(dayOf(end), first + 1);
  /** The value axis of the points in effect from `from` to `to` (a point holds to the next). */
  const axisOf = (from: number, to: number) => {
    const inView = points.filter((p, i) => {
      const next = points[i + 1];
      return dayOf(p.date) <= to && (next === undefined || dayOf(next.date) >= from);
    });
    const [low, high] = extent(
      (inView.length > 0 ? inView : points).map((p) => p.value),
      0.08,
    );
    // 4 to 6 levels, each a faint grid line with its value in the gutter (UX5).
    const ticks = niceTicks(low, high, 5)
      .filter((value) => value >= low && value <= high)
      .map((value) => [value, format(value, 'number')] as const);
    return { low, high, ticks };
  };
  const view = usePageChart({
    domain: [first, final],
    width: W,
    plot: (from, to) => ({
      left: axisRoom(
        axisOf(from, to).ticks.map(([, text]) => text),
        TICK_PX * textScale,
      ),
      right: RIGHT,
      top: TOP,
      bottom: AXIS,
    }),
  });
  const last = points.at(-1);
  if (last === undefined) return null;
  const { plot, x: px } = view;
  const { low, high, ticks } = axisOf(view.from, view.to);
  const py = scale([low, high], [H - AXIS, TOP]);
  const xy = points.map((p) => [px(dayOf(p.date)), py(p.value)] as const);
  const line =
    series.shape === 'steps'
      ? xy
          .flatMap(([x, y], i) => {
            const next = xy[i + 1]?.[0] ?? px(final);
            return [at(x, y), at(next, y)];
          })
          .join(' ')
      : xy.map(([x, y]) => at(x, y)).join(' ');
  const firstYear = new Date(view.from * DAY_MS).getUTCFullYear();
  const lastYear = new Date(view.to * DAY_MS).getUTCFullYear();
  const years = niceTicks(firstYear, lastYear, Math.max(2, Math.round(W / 90))).filter(
    (year) => Number.isInteger(year) && dayOf(`${String(year)}-01-01`) >= view.from,
  );
  // The last point on or before the day under the pointer: a step is in effect until the next.
  const hover =
    view.hover === null
      ? null
      : Math.max(
          points.findLastIndex((p) => dayOf(p.date) <= (view.hover ?? 0)),
          0,
        );
  const shown = hover === null ? last : (points[hover] ?? last);
  return (
    <div className={styles.macroChart}>
      <span className={styles.macroName}>{series.name}</span>
      <ChartFrame
        figure={box}
        title={series.name}
        label={`${series.name}: ${macroAmount(series, last.value)} on ${macroWhen(series, last.date)}`}
        width={W}
        height={H}
        plot={plot}
        view={view}
        readout={
          <span
            className={styles.macroRead}
            data-digits={series.id === 'usd_ils_boi' ? '' : undefined}
          >
            {`${macroAmount(series, shown.value)} (${macroWhen(series, shown.date)})`}
          </span>
        }
        axes={
          <>
            <line
              className={styles.macroAxis}
              x1={plot.left}
              x2={W - RIGHT}
              y1={H - AXIS}
              y2={H - AXIS}
            />
            {ticks.map(([value, text]) => (
              <g key={value}>
                <line
                  className={styles.macroGrid}
                  x1={plot.left}
                  x2={W - RIGHT}
                  y1={py(value)}
                  y2={py(value)}
                />
                <text
                  className={styles.macroTick}
                  x={plot.left - 4}
                  y={py(value)}
                  textAnchor="end"
                  dominantBaseline="middle"
                >
                  {text}
                </text>
              </g>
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
            {/* Zoomed inside a year: the window's first and last day instead. */}
            {view.zoomed && years.length < 2 && (
              <>
                <text className={styles.macroTick} x={plot.left} y={H - 5}>
                  {formatDay(isoOf(view.from))}
                </text>
                <text className={styles.macroTick} x={W - RIGHT} y={H - 5} textAnchor="end">
                  {formatDay(isoOf(view.to))}
                </text>
              </>
            )}
          </>
        }
        footer={
          <p className={styles.meta}>
            {series.note}
            {series.stale && ' (the last refresh failed)'}
          </p>
        }
      >
        {low < 0 && high > 0 && (
          <line className={styles.macroZero} x1={plot.left} x2={W - RIGHT} y1={py(0)} y2={py(0)} />
        )}
        <polyline className={styles.macroLine} data-series={series.name} points={line} />
        {hover !== null && (
          <circle
            className={styles.macroDot}
            data-png="skip"
            cx={px(dayOf(shown.date))}
            cy={py(shown.value)}
            r={3}
          />
        )}
      </ChartFrame>
    </div>
  );
}
