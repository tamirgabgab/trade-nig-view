import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { nearest, usePageChart } from '../components/pageChart/usePageChart.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import research from '../research/Research.module.css';
import { useSettingsStore } from '../store/settingsStore.ts';
import { format } from '../components/formatNumber.ts';
import { axisRoom, extent, niceTicks, scale } from '../components/plotScale.ts';

const RIGHT = 8;
const H = 120;
const PAD = 12;
/** The ticks' font, `--text-caption`, before the text scale. */
const TICK_PX = 11;

/** An SVG coordinate to a tenth of a pixel (not a displayed number). */
const at = (v: number) => String(Math.round(v * 10) / 10);

/**
 * The forward record's Sharpe over each 63 sessions, a year's rate (AG5, answer 88), against its
 * models' out-of-sample Sharpe (a dashed line): an edge that fades shows as a slope down. The
 * pointer reads the window under it; a drag zooms to a range of them (UT6).
 */
export function RollingSharpe({
  values,
  reference,
}: {
  values: readonly number[];
  reference: number | null;
}) {
  const [ref, width] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const n = values.length;
  const last = Math.max(n - 1, 0);
  /** The value axis over the windows shown (and either side); 0 and the reference until a zoom. */
  const axisOf = (from: number, to: number) => {
    const shown = values.filter((_, i) => i >= Math.floor(from) && i <= Math.ceil(to));
    const whole = from <= 0 && to >= last;
    const all = !whole ? shown : reference === null ? [...shown, 0] : [...shown, 0, reference];
    const [lo, hi] = extent([Math.min(...all), Math.max(...all)], 0.1);
    return { lo, hi, ticks: niceTicks(lo, hi, 3).map((t) => [t, format(t, 'ratio')] as const) };
  };
  const view = usePageChart({
    domain: [0, last],
    data: String(values.at(-1)),
    width,
    plot: (from, to) => ({
      left: axisRoom(
        axisOf(from, to).ticks.map(([, text]) => text),
        TICK_PX * textScale,
      ),
      right: RIGHT,
      top: PAD,
      bottom: PAD,
    }),
  });
  const { plot, x } = view;
  const { lo, hi, ticks } = axisOf(view.from, view.to);
  const y = scale([lo, hi], [H - PAD, PAD]);
  const d = values.map((v, i) => `${i === 0 ? 'M' : 'L'}${at(x(i))},${at(y(v))}`);
  const hover = nearest(view.hover, n);
  const read = hover ?? last;
  return (
    <ChartFrame
      figure={ref}
      className={research.figure}
      title="Rolling Sharpe"
      label={`Rolling Sharpe of 63 sessions: ${format(values.at(-1) ?? 0, 'ratio')} at the last${reference !== null ? `, against ${format(reference, 'ratio')} out of sample` : ''}`}
      width={width}
      height={H}
      plot={plot}
      view={view}
      cursor={hover === null ? null : x(hover)}
      readout={`Window ${format(read + 1, 'count')} of ${format(n, 'count')}: ${format(values[read] ?? 0, 'ratio')}`}
      axes={ticks.map(([t, text]) => (
        <g key={t}>
          <line className={research.grid} x1={plot.left} x2={width - RIGHT} y1={y(t)} y2={y(t)} />
          <text className={`${research.tick} ${research.tickEnd}`} x={plot.left - 4} y={y(t) + 3}>
            {text}
          </text>
        </g>
      ))}
    >
      {reference !== null && (
        <line
          className={research.base}
          x1={plot.left}
          x2={width - RIGHT}
          y1={y(reference)}
          y2={y(reference)}
        />
      )}
      <path className={research.line} data-series="Rolling Sharpe" d={d.join('')} />
    </ChartFrame>
  );
}
