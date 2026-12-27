import { useId, useMemo, useState, type PointerEvent } from 'react';

import type { HindsightAction, HindsightLine } from '../../api/hindsight.ts';
import { formatDay } from '../../components/calendar.ts';
import { highest, lowest } from '../../components/equityCurve.ts';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { ChartFrame } from '../../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../../components/pageChart/usePageChart.ts';
import { axisRoom, logTicks, nearestIndex, niceTicks, scale } from '../../components/plotScale.ts';
import { useHindsightStore } from '../../store/hindsightStore.ts';
import { useSettingsStore } from '../../store/settingsStore.ts';
import { dayOf } from '../plannerCharts.ts';
import styles from '../Planner.module.css';
import { plainPercent, shekels, signedShekels } from '../plannerFormat.ts';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { useChartWidth } from '../useChartWidth.ts';
import { YearAxis } from '../YearAxis.tsx';
import own from './Hindsight.module.css';
import { HindsightLegend } from './HindsightLegend.tsx';
import {
  autoLog,
  CASH,
  deedsOf,
  largestOf,
  painted,
  paintOf,
  runsOf,
  type Money,
  type Run,
} from './hindsightGraph.ts';

const PLOT = 300;
const TOP = 12;
const AXIS = 24;
const RIGHT = 12;
/** The strip of the shares under a log scale's plot, and the gap above it. */
const STRIP = 14;
const GAP = 6;
const TICK_PX = 11;
const NAME_PX = 12;
/** A mark needs this much width, or none is drawn until the graph is zoomed. */
const MARK_ROOM = 8;

type Scale = 'auto' | 'linear' | 'log';
const SCALES: readonly (readonly [Scale, string])[] = [
  ['auto', 'Auto'],
  ['linear', 'Linear'],
  ['log', 'Log'],
];
const MONEY: readonly (readonly [Money, string])[] = [
  ['net', 'Net, if all of it were sold'],
  ['real', 'Net, real'],
  ['held', 'Held, before a sale’s costs and tax'],
];
const LINE: Record<Money, string> = { net: 'Net', real: 'Net, real', held: 'Held' };

// eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
const px = (v: number) => v.toFixed(1);

/** An area to paint: a run of days between a floor and a ceiling, in px. */
interface Fill {
  run: Run;
  floor: (i: number) => number;
  ceiling: (i: number) => number;
}

/**
 * My money over time (MX3b, ADR 0282): the best route's line, painted by what was held. On a linear
 * scale a day's holdings are stacked and add up to the line. On a log scale, where parts do not add
 * up by eye, the area has the colour of the largest one and a strip under it shows every share.
 * A click on a mark asks for its day's rows (`onPick`); `mark` is the day marked, a new object each
 * time it is asked for.
 */
export function HindsightChart({
  line,
  actions,
  mark,
  without: free,
  onPick,
}: {
  line: HindsightLine;
  actions: readonly HindsightAction[];
  mark: { day: string } | null;
  /** What the line without the limits is called. */
  without: string;
  onPick: (day: string) => void;
}) {
  const [box, W] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const colours = useHindsightStore((s) => s.colours);
  const [axis, setAxis] = useState<Scale>('auto');
  const [money, setMoney] = useState<Money>('net');
  const [withFree, setFree] = useState(false);
  const [withEven, setEven] = useState(false);
  const [withIndex, setIndex] = useState(false);
  const hatch = `hatch${useId().replace(/[^A-Za-z0-9_-]/g, '')}`;

  const { days, total, parts, put, even, without, index } = useMemo(
    () => painted(line, money),
    [line, money],
  );
  const runs = useMemo(
    () => ({ each: parts.flatMap(runsOf), largest: largestOf(parts, days.length) }),
    [parts, days],
  );
  // Not kept: their amounts follow Hide amounts.
  const deeds = deedsOf(actions, shekels);
  const auto = useMemo(() => autoLog(total), [total]);
  const beside = [
    ...(withFree && without !== null ? [{ name: free, values: without, key: own.without }] : []),
    ...(withEven && even !== null ? [{ name: 'Equal split', values: even, key: own.even }] : []),
    ...(withIndex && index !== null ? [{ name: 'S&P 500', values: index, key: own.index }] : []),
  ];
  const positive = lowest(total) > 0;
  const log = positive && (axis === 'log' || (axis === 'auto' && auto));
  const why =
    axis === 'linear' || (axis === 'log' && positive)
      ? ''
      : !positive
        ? 'Linear: on some day nothing was left, which a log scale cannot show. '
        : log
          ? 'Auto: log, as the money is under ¼ of its top for half of the days or more. '
          : 'Auto: linear, as the money is over ¼ of its top for most of the days. ';

  const first = days[0] ?? 0;
  const last = Math.max(days.at(-1) ?? 0, first + 1);
  const bottom = TOP + PLOT;
  const strip = bottom + GAP;
  const H = bottom + (log ? GAP + STRIP : 0) + AXIS;
  /** The value axis over the days shown, and its ticks. A linear one starts at zero: a painted
   *  area over anything else would show the parts out of proportion. */
  const axisOf = (from: number, to: number) => {
    const a = Math.max(
      days.findLastIndex((d) => d <= from),
      0,
    );
    const b = days.findIndex((d) => d >= to);
    const seen = [total, put, ...beside.map((other) => other.values)].map((values) =>
      values.slice(a, b < 0 ? undefined : b + 1).filter((v) => v > 0),
    );
    const top = Math.max(...seen.map(highest), 1) * (log ? 1.08 : 1.04);
    const low = log ? Math.min(...seen.map(lowest)) / 1.15 : 0;
    const y = scale([low, top], [bottom, TOP], log);
    const ticks = (log ? logTicks(low, top, 6) : niceTicks(low, top, 5)).filter(
      (t) => y(t) > TOP + 6 && y(t) < bottom - 6,
    );
    return { y, low, ticks };
  };
  // Room at both ends for a whole mark.
  const edge = (last - first) * 0.008;
  const view = usePageChart({
    domain: [first - edge, last + edge],
    data: `${String(line.net.at(-1))}|${String(line.net.length)}`,
    width: W,
    // The left axis as wide as its widest label (UT1).
    plot: (from, to) => ({
      left: axisRoom(axisOf(from, to).ticks.map(shekels), TICK_PX * textScale),
      right: RIGHT,
      top: TOP,
      bottom: AXIS,
    }),
  });
  const { plot, x } = view;
  const marked = mark === null ? null : dayOf(mark.day);
  const [seen, setSeen] = useState(mark);
  if (mark !== seen) {
    setSeen(mark);
    // A day out of the window zoomed to is shown by the whole graph.
    if (marked !== null && (marked < view.from || marked > view.to)) view.reset();
  }
  const { y, low, ticks } = axisOf(view.from, view.to);
  const right = W - RIGHT;
  const xOf = (i: number) => x(days[i] ?? 0);

  /** A line; what a log scale has no place for (an account a fee emptied) runs along its foot. */
  const path = (values: readonly number[]) =>
    values.map((v, i) => `${i === 0 ? 'M' : 'L'}${px(xOf(i))},${px(y(Math.max(v, low)))}`).join('');
  /** What was put in holds until the next deposit. */
  const steps = put
    .map((v, i) => (i === 0 ? `M${px(xOf(i))},${px(y(v))}` : `H${px(xOf(i))}V${px(y(v))}`))
    .join('');
  const areaOf = ({ run, floor, ceiling }: Fill) => {
    const inside = Array.from({ length: run.to - run.from + 1 }, (_, k) => run.from + k);
    const up = inside.map((i) => `${px(xOf(i))},${px(ceiling(i))}`);
    const back = inside.reverse().map((i) => `${px(xOf(i))},${px(floor(i))}`);
    return `M${[...up, ...back].join('L')}Z`;
  };
  const paint = (name: string) => (name === CASH ? `url(#${hatch})` : paintOf(colours, name));

  /** Each part on the ones before it. */
  const stack = (to: (value: number, i: number) => number): Fill[] =>
    runs.each.map((run) => ({
      run,
      floor: (i) => to(run.part.under[i] ?? 0, i),
      ceiling: (i) => to((run.part.under[i] ?? 0) + (run.part.values[i] ?? 0), i),
    }));
  const fills: Fill[] = log
    ? runs.largest.map((run) => ({
        run,
        floor: () => bottom,
        ceiling: (i) => y(total[i] ?? 0),
      }))
    : stack((value) => y(value));
  const shares = log ? stack((value, i) => strip + STRIP * (1 - value / (total[i] ?? 1))) : [];

  /** The names of the areas with room for one, in the middle of what is seen of them. */
  const labels = fills.flatMap(({ run, floor, ceiling }) => {
    const [a, b] = [Math.max(xOf(run.from), plot.left), Math.min(xOf(run.to), right)];
    if (b - a < axisRoom([run.part.name], NAME_PX * textScale)) return [];
    const middle = (a + b) / 2;
    const share = (middle - plot.left) / Math.max(right - plot.left, 1);
    const i = nearestIndex(days, view.from + share * (view.to - view.from));
    if (floor(i) - ceiling(i) < 1.5 * NAME_PX * textScale) return [];
    return [{ run, x: middle, y: (floor(i) + ceiling(i)) / 2 }];
  });

  const inWindow = deeds.filter((d) => dayOf(d.date) >= view.from && dayOf(d.date) <= view.to);
  const roomFor = (some: typeof deeds) => some.length * MARK_ROOM <= right - plot.left;
  const deposits = inWindow.filter((d) => d.deposit);
  const trades = inWindow.filter((d) => d.trade);
  const crowded = !roomFor(deposits) || !roomFor(trades);
  const markOf = (d: (typeof deeds)[number]) => ({
    className: own.mark,
    // Not the zoom's drag: a press on a mark is its click.
    onPointerDown: (event: PointerEvent) => {
      event.stopPropagation();
    },
    onClick: () => {
      onPick(d.date);
    },
  });

  const read = nearestIndex(days, view.hover ?? marked ?? last);
  const date = line.dates[read] ?? '';
  const now = total[read] ?? 0;
  const inHand = parts.filter((part) => (part.values[read] ?? 0) > 0);
  const holds =
    inHand.length === 1
      ? inHand[0]?.name
      : inHand
          .map((part) => `${part.name} ${plainPercent((part.values[read] ?? 0) / now)}`)
          .join(', ');
  const deed = deeds.find((d) => d.date === date);
  const names = line.holdings.map((h) => h.name);
  return (
    <ChartFrame
      figure={box}
      className={`${styles.histogram} ${own.graph}`}
      title="My money over time"
      label={
        `My money over time: ${LINE[money]} ${shekels(total.at(-1))} on ${formatDay(line.dates.at(-1) ?? '')}, ` +
        `${shekels(put.at(-1))} put in. Held: ${names.join(', ')}`
      }
      width={W}
      height={H}
      plot={plot}
      view={view}
      cursor={view.hover === null ? null : x(days[read] ?? 0)}
      readout={
        <>
          {[
            formatDay(date),
            `${LINE[money]} ${shekels(now)}`,
            `Profit ${signedShekels(now - (put[read] ?? 0))}`,
            `Put in ${shekels(put[read])}`,
            ...beside.map((other) => `${other.name} ${shekels(other.values[read])}`),
          ].join(' · ')}
          <br />
          {[holds, deed?.text].filter(Boolean).join(' · ')}
        </>
      }
      controls={
        <div className={own.controls}>
          <PlannerSelect label="The line" value={money} options={MONEY} onChange={setMoney} />
          <PlannerSelect label="Scale" value={axis} options={SCALES} onChange={setAxis} />
          {line.without !== null && (
            <PlannerCheck
              label={free}
              checked={withFree}
              off={without === null}
              onChange={setFree}
            />
          )}
          <PlannerCheck
            label="Equal split"
            checked={withEven}
            off={even === null}
            onChange={setEven}
          />
          {line.index !== null && (
            <PlannerCheck
              label="S&P 500"
              checked={withIndex}
              off={index === null}
              onChange={setIndex}
            />
          )}
        </div>
      }
      axes={
        <>
          <line className={styles.baseline} x1={plot.left} x2={right} y1={bottom} y2={bottom} />
          {ticks.map((value) => (
            <g key={value} className={styles.grid}>
              <line x1={plot.left} x2={right} y1={y(value)} y2={y(value)} />
              <text className={styles.axisTick} x={plot.left - 4} y={y(value) + 4} textAnchor="end">
                {shekels(value)}
              </text>
            </g>
          ))}
          <YearAxis view={view} width={W} y={H - 7} />
        </>
      }
      footer={
        <>
          <HindsightLegend
            lines={[
              { name: LINE[money], key: own.net },
              { name: 'Put in', key: own.put },
              ...beside,
            ]}
            names={names}
          />
          <p className={styles.note}>
            {why}
            {log &&
              'The area has the colour of the largest holding; the strip under it shows every share. '}
            A triangle is a deposit and a dot is a trade: click one to find its row.
            {crowded && ' Zoom in to see them all.'}
          </p>
        </>
      }
    >
      <defs>
        <pattern
          id={hatch}
          width={6}
          height={6}
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(45)"
        >
          <rect className={own.hatchGround} width={6} height={6} />
          <line className={own.hatchLine} x1={0} x2={0} y1={0} y2={6} />
        </pattern>
      </defs>
      {[...fills, ...shares].map((fill, i) => (
        <path
          key={i}
          className={own.area}
          data-series={fill.run.part.name}
          data-cash={fill.run.part.name === CASH || undefined}
          style={{ fill: paint(fill.run.part.name) }}
          d={areaOf(fill)}
        />
      ))}
      {beside.map((other) => (
        <path
          key={other.name}
          className={other.key}
          data-series={other.name}
          d={path(other.values)}
        />
      ))}
      <path className={own.put} data-series="Put in" d={steps} />
      <path className={own.net} data-series={LINE[money]} d={path(total)} />
      {labels.map(({ run, ...place }) => (
        <text
          key={`${run.part.name}${String(run.from)}`}
          className={styles.stepName}
          {...place}
          dy="0.35em"
          textAnchor="middle"
        >
          {run.part.name}
        </text>
      ))}
      {marked !== null && (
        <line
          className={own.picked}
          data-png="skip"
          x1={x(marked)}
          x2={x(marked)}
          y1={TOP}
          y2={bottom}
        />
      )}
      {roomFor(deposits) &&
        deposits.map((d) => (
          <path
            key={d.date}
            {...markOf(d)}
            data-mark="deposit"
            d={`M${px(x(dayOf(d.date)) - 5)},${px(bottom)}h10l-5,-9Z`}
          >
            <title>{`${formatDay(d.date)}: ${d.text}`}</title>
          </path>
        ))}
      {roomFor(trades) &&
        trades.map((d) => (
          <circle
            key={d.date}
            {...markOf(d)}
            data-mark="trade"
            cx={x(dayOf(d.date))}
            cy={y(total[nearestIndex(days, dayOf(d.date))] ?? 0)}
            r={4}
          >
            <title>{`${formatDay(d.date)}: ${d.text}`}</title>
          </circle>
        ))}
    </ChartFrame>
  );
}

function PlannerCheck({
  label,
  checked,
  off,
  onChange,
}: {
  label: string;
  checked: boolean;
  off: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className={panel.check}>
      <input
        type="checkbox"
        checked={checked && !off}
        disabled={off}
        onChange={(event) => {
          onChange(event.target.checked);
        }}
      />
      {label}
    </label>
  );
}
