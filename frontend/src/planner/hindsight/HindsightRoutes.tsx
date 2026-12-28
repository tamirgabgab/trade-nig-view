import type { HindsightKnown } from '../../api/hindsight.ts';
import { format } from '../../components/formatNumber.ts';
import { ChartFrame } from '../../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../../components/pageChart/usePageChart.ts';
import { logTicks, niceTicks } from '../../components/plotScale.ts';
import styles from '../Planner.module.css';
import { plainPercent, shekels } from '../plannerFormat.ts';
import { useChartWidth } from '../useChartWidth.ts';
import own from './Hindsight.module.css';
import type { WayRow } from './hindsightLuck.ts';

const BARS = 110;
const NAME = 16;
const AXIS = 24;
const SIDE = 10;
const TOP = 6;

/** How many random routes left how much, and where each way stands among them (MX7). On a log axis:
 *  a route multiplies what it has, so on a plain one a few would hide all the others. */
export function HindsightRoutes({
  routes,
  ways,
}: {
  routes: HindsightKnown['routes'];
  ways: readonly WayRow[];
}) {
  const [box, W] = useChartWidth();
  const log = routes.low > 0;
  const at = (value: number) => (log ? Math.log10(value) : value);
  const back = (value: number) => (log ? 10 ** value : value);
  const finals = ways.map((w) => w.left.final).filter((v) => v > 0 || !log);
  const low = at(Math.min(routes.low, ...finals));
  const high = at(Math.max(routes.high, ...finals));
  // The names stand over the bars, a line each, so that none is over another.
  const foot = TOP + ways.length * NAME + BARS;
  const H = foot + AXIS;
  const pad = Math.max((high - low) * 0.02, 1e-9);
  const view = usePageChart({
    domain: [low - pad, high + pad],
    data: `${String(routes.count)}|${String(routes.quantiles[2])}`,
    width: W,
    plot: { left: SIDE, right: SIDE, top: TOP, bottom: AXIS },
  });
  const { plot, x, hover } = view;
  const tallest = Math.max(...routes.counts, 1);
  const bars = routes.counts.map((count, k) => ({
    count,
    from: routes.edges[k] ?? 0,
    to: routes.edges[k + 1] ?? 0,
  }));
  const read =
    hover === null ? undefined : bars.find((b) => at(b.from) <= hover && hover < at(b.to));
  const ticks = (log ? logTicks : niceTicks)(
    back(view.from),
    back(view.to),
    Math.max(2, Math.round(W / 110)),
  );
  const title = 'What the random routes left';
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title={title}
      label={`${title}: ${format(routes.count, 'count')} routes, from ${shekels(routes.low)} to ${shekels(routes.high)}`}
      width={W}
      height={H}
      plot={plot}
      view={view}
      readout={
        read === undefined
          ? `The middle one: ${shekels(routes.quantiles[2])}`
          : `${shekels(read.from)} to ${shekels(read.to)}: ${format(read.count, 'count')} routes, ${plainPercent(read.count / routes.count)}`
      }
      axes={
        <>
          {ticks.map((value) => (
            <g key={value} className={styles.grid}>
              <line x1={x(at(value))} x2={x(at(value))} y1={TOP} y2={foot} />
              <text className={styles.axisTick} x={x(at(value))} y={H - 7} textAnchor="middle">
                {shekels(value)}
              </text>
            </g>
          ))}
          <line className={styles.baseline} x1={SIDE} x2={W - SIDE} y1={foot} y2={foot} />
        </>
      }
    >
      <g className={styles.marks}>
        {bars.map(({ count, from, to }) => {
          const tall = (count / tallest) * BARS;
          return (
            <rect
              key={from}
              x={x(at(from)) + 0.5}
              width={Math.max(x(at(to)) - x(at(from)) - 1, 1)}
              y={foot - tall}
              height={tall}
            />
          );
        })}
      </g>
      {ways.map(({ key, name, left }, k) => {
        if (log && left.final <= 0) return null;
        const px = x(at(left.final));
        const right = px < W / 2;
        return (
          <g key={key} className={own.way}>
            <line x1={px} x2={px} y1={TOP + k * NAME + 3} y2={foot} />
            <text
              x={right ? px + 5 : px - 5}
              y={TOP + k * NAME + 12}
              textAnchor={right ? 'start' : 'end'}
            >
              {name}
            </text>
          </g>
        );
      })}
    </ChartFrame>
  );
}
