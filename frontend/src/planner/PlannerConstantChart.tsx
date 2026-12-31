import type { ConstantResult } from '../api/planner.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { around, closest, usePageChart } from '../components/pageChart/usePageChart.ts';
import { axisRoom, extent, niceTicks, scale } from '../components/plotScale.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Planner.module.css';
import { axisValue, type ConstantAxis } from './constantRates.ts';
import { inline, shekels, signedShekels } from './plannerFormat.ts';
import { useChartWidth } from './useChartWidth.ts';

const H = 240;
const TOP = 12;
const AXIS = 24;
const RIGHT = 12;
const TICK_PX = 11;
type Point = ConstantResult['curve'][number];

/** The points with the zero between two of opposite signs, so each side's area ends on it. */
function withZeros(curve: readonly Point[]): Point[] {
  return curve.flatMap((p, i) => {
    const q = curve[i + 1];
    if (q === undefined || p.difference * q.difference >= 0) return [p];
    const share = p.difference / (p.difference - q.difference);
    return [p, { value: p.value + share * (q.value - p.value), difference: 0 }];
  });
}

/**
 * The pair's difference along one input at constant rates (CR2): blue where the first option ends
 * ahead, orange where the second does, a dot where they are equal, a ring at the input's value now.
 * The pointer reads the nearest point; a drag zooms.
 */
export function PlannerConstantChart({
  result,
  axis,
  names,
}: {
  result: Pick<ConstantResult, 'curve' | 'difference' | 'solutions'>;
  /** The input the curve runs along. */
  axis: Pick<ConstantAxis, 'id' | 'label' | 'unit' | 'value'>;
  names: readonly [string, string];
}) {
  const [box, W] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const curve = result.curve;
  const [first, last] = [curve[0]?.value ?? 0, curve.at(-1)?.value ?? 1];
  const show = (value: number) => axisValue(axis.unit, value);
  const heights = (from: number, to: number) => {
    const shown = around(curve, (p) => p.value, from, to).map((p) => p.difference);
    const range = extent([0, ...shown], 0.06);
    const py = scale(range, [H - AXIS, TOP]);
    const ticks = (count: number) =>
      niceTicks(...range, count).filter((v) => py(v) > TOP + 6 && py(v) < H - AXIS - 6);
    const few = ticks(4);
    // A step rounded up may leave the zero alone, which is no scale.
    return { py, ticks: few.length > 1 ? few : ticks(8) };
  };
  const view = usePageChart({
    domain: [first, last],
    data: `${axis.id}|${String(curve[0]?.difference)}|${String(curve.at(-1)?.difference)}`,
    width: W,
    plot: (from, to) => ({
      left: axisRoom(heights(from, to).ticks.map(shekels), TICK_PX * textScale),
      right: RIGHT,
      top: TOP,
      bottom: AXIS,
    }),
  });
  const { plot, x: px } = view;
  const { py, ticks } = heights(view.from, view.to);
  // Whole years on an axis of months, unless a zoom leaves too few of them.
  const months = axis.unit === 'months';
  const unit = months && view.to - view.from >= 48 ? 12 : 1;
  const across = niceTicks(view.from / unit, view.to / unit, Math.max(2, Math.round(W / 130)))
    .filter((v) => !months || Number.isInteger(v))
    .map((v) => v * unit)
    .filter((v) => px(v) > plot.left + 12 && px(v) < W - RIGHT - 12);
  // eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
  const dot = (value: number, height: number) => `${px(value).toFixed(1)},${py(height).toFixed(1)}`;
  const whole = withZeros(curve);
  const area = (sign: 1 | -1) =>
    [
      dot(first, 0),
      ...whole.map((p) => dot(p.value, sign * Math.max(sign * p.difference, 0))),
      dot(last, 0),
    ].join(' ');
  const hover = closest(
    curve.map((p) => p.value),
    view.hover,
  );
  const read = hover === null ? { value: axis.value, difference: result.difference } : curve[hover];
  const minus = `${names[0]} minus ${inline(names[1])}`;
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title={`${minus} by ${inline(axis.label)}`}
      label={`${minus} by ${inline(axis.label)}, at constant rates`}
      width={W}
      height={H}
      plot={plot}
      view={view}
      cursor={hover === null || read === undefined ? null : px(read.value)}
      readout={
        read !== undefined &&
        `${axis.label} ${show(read.value)}: ${minus} ${signedShekels(read.difference)}`
      }
      axes={
        <>
          {ticks.map((value) => (
            <g key={value} className={styles.grid}>
              <line x1={plot.left} x2={W - RIGHT} y1={py(value)} y2={py(value)} />
              <text
                className={styles.axisTick}
                x={plot.left - 4}
                y={py(value) + 4}
                textAnchor="end"
              >
                {shekels(value)}
              </text>
            </g>
          ))}
          {across.map((value) => (
            <text
              key={value}
              className={styles.axisTick}
              x={px(value)}
              y={H - 7}
              textAnchor="middle"
            >
              {show(value)}
            </text>
          ))}
          <line className={styles.zero} x1={plot.left} x2={W - RIGHT} y1={py(0)} y2={py(0)} />
        </>
      }
      footer={
        <div className={styles.legend}>
          <span className={styles.keyA}>{names[0]} ahead</span>
          <span className={styles.keyB}>{names[1]} ahead</span>
        </div>
      }
    >
      <g className={styles.marks}>
        <polygon className={styles.a2} points={area(1)} />
        <polygon className={styles.b2} points={area(-1)} />
      </g>
      <g className={styles.evenLine}>
        <polyline
          data-series="Difference"
          points={curve.map((p) => dot(p.value, p.difference)).join(' ')}
        />
        {result.solutions.map((value) => (
          <circle key={value} cx={px(value)} cy={py(0)} r={4}>
            <title>{`Equal at ${show(value)}`}</title>
          </circle>
        ))}
      </g>
      <g className={styles.today}>
        <circle cx={px(axis.value)} cy={py(result.difference)} r={5}>
          <title>{`Now: ${show(axis.value)}`}</title>
        </circle>
      </g>
    </ChartFrame>
  );
}
