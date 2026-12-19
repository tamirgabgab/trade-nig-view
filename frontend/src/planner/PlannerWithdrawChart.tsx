import type { WithdrawRow } from '../api/planner.ts';
import { ChartFrame } from '../components/pageChart/ChartFrame.tsx';
import { around, closest, usePageChart } from '../components/pageChart/usePageChart.ts';
import { extent, niceTicks, scale } from '../components/plotScale.ts';
import styles from './Planner.module.css';
import { shekels } from './plannerFormat.ts';
import { useChartWidth } from './useChartWidth.ts';
import { datesIn } from '../components/calendar.ts';

const SIDE = 10;
const TITLE = 18;
const BALANCE = 150;
const INCOME = 90;
const GAP = 12;
const AXIS = 24;
const H = 2 * TITLE + BALANCE + GAP + INCOME + AXIS;
/** The panel a target rule's injections add below the income (TY1). */
const INJECTED = TITLE + GAP + INCOME;
/** Plans shorter than this many months get their axis in months. */
const SHORT_PLAN = 48;

interface Panel {
  title: string;
  /** Its value's name in the readout. */
  name: string;
  top: number;
  height: number;
  value: (row: WithdrawRow) => number;
  floor: (row: WithdrawRow) => number;
  ceiling: (row: WithdrawRow) => number;
  /** The start row holds nothing for this panel (no income on the first day). */
  fromStart: boolean;
  /** A second line: the account with the apartment. */
  total?: (row: WithdrawRow) => number;
}

interface PlannerWithdrawChartProps {
  rows: readonly WithdrawRow[];
  /** In shekels of the first day, not in the shekels of each month. */
  real: boolean;
  /** The first month a fixed amount was not paid in full (a target rule: the first failed). */
  depleted: number | null;
  /** The plan has an apartment: the balance panel adds the account with it. */
  home: boolean;
  /** What the mark at ``depleted`` says. */
  ends?: string;
}

/**
 * The plan over time: the account's balance above and the month's income below, on one time
 * axis and each on its own scale. The band around a line is the same plan at the two bounds of
 * the tax (a cost share of 0 and of 100%). With an apartment, a second line above is the account
 * and what the apartment's sale would leave. The pointer reads the month nearest it; a drag zooms
 * to a range of months (UT6) and each panel's scale fits the months shown.
 */
export function PlannerWithdrawChart({
  rows,
  real,
  depleted,
  home,
  ends = 'The money ends',
}: PlannerWithdrawChartProps) {
  const [box, W] = useChartWidth();
  const last = rows.at(-1)?.month ?? 1;
  const view = usePageChart({
    domain: [0, last],
    data: `${String(rows.at(-1)?.balance)}|${String(rows.at(-1)?.net)}`,
    width: W,
    plot: { left: SIDE, right: SIDE, top: TITLE, bottom: AXIS },
  });
  const { plot, x: px } = view;
  const deflate = (row: WithdrawRow) => (real ? row.prices : 1);
  // A third panel only when money came from outside (a target rule's injections).
  const injecting = rows.some((r) => r.injected > 0);
  const height = H + (injecting ? INJECTED : 0);
  const injected = (row: WithdrawRow) => row.injected / deflate(row);
  const panels: Panel[] = [
    {
      title: real ? 'Balance, in shekels of the first day' : 'Balance',
      name: 'Balance',
      top: TITLE,
      height: BALANCE,
      value: (row) => row.balance / deflate(row),
      floor: (row) => row.balance_floor / deflate(row),
      ceiling: (row) => row.balance_ceiling / deflate(row),
      fromStart: true,
      ...(home ? { total: (row: WithdrawRow) => (row.balance + row.home) / deflate(row) } : {}),
    },
    {
      title: real ? 'Income a month, in shekels of the first day' : 'Income a month',
      name: 'Income',
      top: 2 * TITLE + BALANCE + GAP,
      height: INCOME,
      value: (row) => row.net / deflate(row),
      floor: (row) => row.net_floor / deflate(row),
      ceiling: (row) => row.net_ceiling / deflate(row),
      fromStart: false,
    },
    ...(injecting
      ? [
          {
            title: real ? 'Injected a month, in shekels of the first day' : 'Injected a month',
            name: 'Injected',
            top: 3 * TITLE + BALANCE + 2 * GAP + INCOME,
            height: INCOME,
            value: injected,
            floor: injected,
            ceiling: injected,
            fromStart: false,
          },
        ]
      : []),
  ];
  // Whole years on the axis; a span too short for a few of them (a short plan, a zoom) in months.
  const whole = (values: number[]) => values.filter((v) => Number.isInteger(v));
  const ticks: [number, string][] =
    view.to - view.from >= SHORT_PLAN
      ? whole(niceTicks(view.from / 12, view.to / 12, 6)).map((year) => [
          year * 12,
          `Year ${String(year)}`,
        ])
      : whole(niceTicks(view.from, view.to, 6)).map((month) => [month, `Month ${String(month)}`]);
  const slot = (W - 2 * SIDE) / Math.max(last, 1);
  /** Each panel's rows, scale and whether its tax bounds differ anywhere. */
  const drawn = panels.map((panel) => {
    const shown = panel.fromStart ? rows : rows.slice(1);
    const all = around(shown, (r) => r.month, view.from, view.to).flatMap((r) => [
      panel.value(r),
      panel.floor(r),
      panel.ceiling(r),
      panel.total?.(r) ?? 0,
    ]);
    const [, high] = extent([...all, 0], 0.06);
    const py = scale([0, high], [panel.top + panel.height, panel.top]);
    const banded = shown.some((r) => Math.abs(panel.ceiling(r) - panel.floor(r)) > 0.5);
    return { panel, shown, high, py, banded };
  });
  const hover = closest(
    rows.map((r) => r.month),
    view.hover,
  );
  const read = rows[hover ?? rows.length - 1];

  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title="Balance and monthly income"
      label={`Balance and monthly income over ${String(last)} months`}
      width={W}
      height={height}
      plot={plot}
      view={view}
      cursor={hover === null || read === undefined ? null : px(read.month)}
      readout={
        read !== undefined &&
        `Month ${String(read.month)} (${datesIn(read.date)})` +
          drawn
            .filter(({ panel }) => panel.fromStart || read.month > 0)
            .map(
              ({ panel }) =>
                ` · ${panel.name} ${shekels(panel.value(read))}` +
                (panel.total === undefined
                  ? ''
                  : ` · with the apartment ${shekels(panel.total(read))}`),
            )
            .join('')
      }
      axes={
        <>
          {drawn.map(({ panel, high, py }) => (
            <g key={panel.title} className={styles.lineX}>
              <text className={styles.seriesName} x={SIDE} y={panel.top - 5}>
                {panel.title}
              </text>
              {niceTicks(0, high, 3)
                .filter((value) => value > 0 && py(value) > panel.top + 8)
                .map((value) => (
                  <g key={value} className={styles.grid}>
                    <line x1={SIDE} x2={W - SIDE} y1={py(value)} y2={py(value)} />
                    <text
                      className={styles.axisTick}
                      x={W - SIDE}
                      y={py(value) - 4}
                      textAnchor="end"
                    >
                      {shekels(value)}
                    </text>
                  </g>
                ))}
              <line
                className={styles.baseline}
                x1={SIDE}
                x2={W - SIDE}
                y1={panel.top + panel.height}
                y2={panel.top + panel.height}
              />
            </g>
          ))}
          {ticks.map(([months, text]) => (
            <text
              key={months}
              className={styles.axisTick}
              x={px(months)}
              y={height - 7}
              // The first and the last label stay inside the chart.
              textAnchor={months <= view.from ? 'start' : months >= view.to ? 'end' : 'middle'}
            >
              {text}
            </text>
          ))}
        </>
      }
      footer={
        <div className={styles.legend}>
          <span className={styles.keyLineX}>The plan at its cost share</span>
          {rows.some(
            (r) => r.balance_floor !== r.balance_ceiling || r.net_floor !== r.net_ceiling,
          ) && (
            <span className={styles.keyBand}>Between the tax bounds (cost share 0% to 100%)</span>
          )}
          {home && (
            <span className={styles.keyLineY}>
              The account and the apartment (what its sale leaves)
            </span>
          )}
        </div>
      }
    >
      {drawn.map(({ panel, shown, py, banded }) => {
        const total = panel.total;
        const at = (row: WithdrawRow, of: (r: WithdrawRow) => number) =>
          // eslint-disable-next-line no-restricted-syntax -- SVG coordinates, not displayed (ADR 0105)
          `${px(row.month).toFixed(1)},${py(of(row)).toFixed(1)}`;
        const band = [
          ...shown.map((row) => at(row, panel.ceiling)),
          ...shown.toReversed().map((row) => at(row, panel.floor)),
        ].join(' ');
        return (
          <g key={panel.title} className={styles.lineX}>
            {banded && <polygon className={styles.band} points={band} />}
            <polyline
              data-series="The plan at its cost share"
              points={shown.map((row) => at(row, panel.value)).join(' ')}
            />
            {total !== undefined && (
              <g className={styles.lineY}>
                <polyline
                  data-series="The account and the apartment"
                  points={shown.map((row) => at(row, total)).join(' ')}
                />
              </g>
            )}
            {shown.map((row) => (
              // A column a month to hover: the line itself is too thin a target.
              <rect
                key={row.month}
                className={styles.hover}
                x={px(row.month) - slot / 2}
                width={slot}
                y={panel.top}
                height={panel.height}
              >
                <title>
                  {`Month ${String(row.month)} (${datesIn(row.date)}): ${shekels(panel.value(row))}` +
                    (banded
                      ? `; between ${shekels(panel.floor(row))} and ${shekels(panel.ceiling(row))} at the tax bounds`
                      : '') +
                    (total === undefined ? '' : `; with the apartment ${shekels(total(row))}`)}
                </title>
              </rect>
            ))}
          </g>
        );
      })}
      {depleted !== null && (
        <g className={styles.mark}>
          <line x1={px(depleted)} x2={px(depleted)} y1={TITLE} y2={height - AXIS} />
          <text
            x={px(depleted)}
            y={TITLE + 28}
            dx={depleted > (view.from + view.to) / 2 ? -6 : 6}
            textAnchor={depleted > (view.from + view.to) / 2 ? 'end' : 'start'}
          >
            {`${ends} in month ${String(depleted)}`}
          </text>
        </g>
      )}
    </ChartFrame>
  );
}
