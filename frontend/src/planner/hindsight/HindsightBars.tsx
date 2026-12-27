import { ChartFrame } from '../../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../../components/pageChart/usePageChart.ts';
import { axisRoom, extent, niceTicks, scale } from '../../components/plotScale.ts';
import { useSettingsStore } from '../../store/settingsStore.ts';
import styles from '../Planner.module.css';
import { useChartWidth } from '../useChartWidth.ts';
import { YearAxis } from '../YearAxis.tsx';

const H = 180;
const TOP = 10;
const AXIS = 24;
const RIGHT = 12;
const TICK_PX = 11;

export interface Bar {
  /** Days, from and until (not in it). */
  from: number;
  to: number;
  value: number;
  /** What the pointer reads on it. */
  text: string;
}

/** Amounts by date (MX3b): a bar each, as wide as its days, up for more and down for less. */
export function HindsightBars({
  title,
  label,
  bars,
  money,
  until,
  least = 1,
}: {
  title: string;
  label: string;
  bars: readonly Bar[];
  money: (value: number) => string;
  /** The last day drawn, when the bars end before it. */
  until?: number;
  /** The least width of a bar, in pixels, while there is room between them. */
  least?: number;
}) {
  const [box, W] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const [low, high] = extent([0, ...bars.map((b) => b.value)], 0.06);
  const y = scale([low, high], [H - AXIS, TOP]);
  const ticks = niceTicks(low, high, 4).filter((t) => y(t) > TOP + 6 && y(t) < H - AXIS - 6);
  const view = usePageChart({
    domain: [bars[0]?.from ?? 0, until ?? bars.at(-1)?.to ?? 1],
    data: `${String(bars.length)}|${String(bars.at(-1)?.value)}`,
    width: W,
    plot: {
      left: axisRoom(ticks.map(money), TICK_PX * textScale),
      right: RIGHT,
      top: TOP,
      bottom: AXIS,
    },
  });
  const { plot, x, hover } = view;
  const read = (hover === null ? undefined : bars.findLast((b) => b.from <= hover)) ?? bars.at(-1);
  const thin = Math.max(1, Math.min(least, (W - plot.left - RIGHT) / (1.5 * bars.length)));
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title={title}
      label={label}
      width={W}
      height={H}
      plot={plot}
      view={view}
      readout={read?.text}
      axes={
        <>
          {ticks.map((value) => (
            <g key={value} className={styles.grid}>
              <line x1={plot.left} x2={W - RIGHT} y1={y(value)} y2={y(value)} />
              <text className={styles.axisTick} x={plot.left - 4} y={y(value) + 4} textAnchor="end">
                {money(value)}
              </text>
            </g>
          ))}
          <line className={styles.zero} x1={plot.left} x2={W - RIGHT} y1={y(0)} y2={y(0)} />
          <YearAxis view={view} width={W} y={H - 7} />
        </>
      }
    >
      <g className={styles.marks}>
        {bars.map(({ from, to, value }) => {
          const wide = x(to) - x(from);
          return (
            <rect
              key={from}
              className={value < 0 ? styles.loss : styles.gain}
              x={x(from)}
              // A gap between bars, while there is room for one.
              width={Math.max(wide > 4 ? wide - 1 : wide, thin)}
              y={Math.min(y(value), y(0))}
              height={Math.max(Math.abs(y(value) - y(0)), 0.5)}
            />
          );
        })}
      </g>
    </ChartFrame>
  );
}
