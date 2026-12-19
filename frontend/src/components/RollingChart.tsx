import { useChartWidth } from '../planner/useChartWidth.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { formatDay } from './calendar.ts';
import styles from './EquityChart.module.css';
import { ChartFrame } from './pageChart/ChartFrame.tsx';
import { nearest, usePageChart } from './pageChart/usePageChart.ts';
import { axisRoom, extent, niceTicks, scale } from './plotScale.ts';

const RIGHT = 12;
const TOP = 8;
const BOTTOM = 18;
const H = 130;
/** The ticks' text size (`--text-small`) before the text scale. */
const TICK_PX = 12;

/** An SVG coordinate to a tenth of a pixel (geometry, not display text). */
const at = (v: number) => String(Math.round(v * 10) / 10);

export interface RollingLine {
  label: string;
  /** A value a session, null in the warm-up and where it is not defined. */
  values: readonly (number | null)[];
  /** `strategy` or `held`: the equity chart's two line styles. */
  look: 'strategy' | 'held';
}

/**
 * One rolling statistic over the run's sessions (XY1): a line a series, broken where a value is
 * missing, a dashed reference (0 for the Sharpe, 1 for the beta) and the first and last day shown.
 * The pointer reads the session under it; a drag zooms to a range of sessions (UT6).
 */
export function RollingChart({
  title,
  days,
  lines,
  reference,
  tick,
  controls = true,
}: {
  title: string;
  days: readonly string[];
  lines: readonly RollingLine[];
  reference: number | null;
  tick: (value: number) => string;
  /** The zoom and Download PNG (false on paper). */
  controls?: boolean;
}) {
  const [ref, width] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const n = days.length;
  const last = Math.max(n - 1, 0);
  /** The value axis over the sessions shown (and either side); the reference until a zoom. */
  const axisOf = (from: number, to: number) => {
    const values = lines.flatMap((l) =>
      l.values.filter(
        (v, i): v is number => v !== null && i >= Math.floor(from) && i <= Math.ceil(to),
      ),
    );
    const whole = from <= 0 && to >= last;
    const [lo, hi] = extent(reference === null || !whole ? values : [...values, reference], 0.1);
    return { lo, hi, ticks: niceTicks(lo, hi, 3).map((t) => [t, tick(t)] as const) };
  };
  const view = usePageChart({
    domain: [0, last],
    data: `${days[0] ?? ''}|${lines.map((l) => String(l.values.findLast((v) => v !== null))).join()}`,
    width,
    zoom: controls,
    plot: (from, to) => ({
      left: axisRoom(
        axisOf(from, to).ticks.map(([, text]) => text),
        TICK_PX * textScale,
      ),
      right: RIGHT,
      top: TOP,
      bottom: BOTTOM,
    }),
  });
  const { plot, x } = view;
  const { lo, hi, ticks } = axisOf(view.from, view.to);
  const y = scale([lo, hi], [H - BOTTOM, TOP]);
  const path = (series: readonly (number | null)[]) =>
    series
      .map((v, i) =>
        v === null ? '' : `${series[i - 1] == null ? 'M' : 'L'}${at(x(i))},${at(y(v))}`,
      )
      .join('');
  const valueText = (v: number | null | undefined) => (v == null ? 'none' : tick(v));
  const summary = lines
    .map((l) => `${l.label} ${valueText(l.values.findLast((v) => v !== null))}`)
    .join(' · ');
  const hover = nearest(view.hover, n);
  const [first, end] = [nearest(Math.ceil(view.from), n), nearest(Math.floor(view.to), n)];
  return (
    <ChartFrame
      figure={ref}
      className={styles.figure}
      title={title}
      label={`${title} at the last: ${summary}`}
      width={width}
      height={H}
      plot={plot}
      view={view}
      png={controls}
      cursor={hover === null ? null : x(hover)}
      readout={
        hover === null
          ? `${title} at the last: ${summary}`
          : `${title} on ${formatDay(days[hover] ?? '')}: ${lines
              .map((l) => `${l.label} ${valueText(l.values[hover])}`)
              .join(' · ')}`
      }
      axes={
        <>
          {ticks.map(([t, text]) => (
            <g key={t}>
              <line className={styles.grid} x1={plot.left} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
              <text className={styles.tick} x={plot.left - 4} y={y(t) + 3}>
                {text}
              </text>
            </g>
          ))}
          {first !== null && end !== null && (
            <>
              <text className={styles.date} x={plot.left} y={H - 4}>
                {formatDay(days[first] ?? '')}
              </text>
              <text className={`${styles.date} ${styles.end}`} x={width - RIGHT} y={H - 4}>
                {formatDay(days[end] ?? '')}
              </text>
            </>
          )}
        </>
      }
    >
      {reference !== null && (
        <line
          className={styles.split}
          x1={plot.left}
          x2={width - RIGHT}
          y1={y(reference)}
          y2={y(reference)}
        />
      )}
      {lines.map((l) => (
        <path key={l.label} className={styles[l.look]} data-series={l.label} d={path(l.values)} />
      ))}
    </ChartFrame>
  );
}
