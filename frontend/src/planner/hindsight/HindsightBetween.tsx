import { useState } from 'react';

import type { HindsightCut, HindsightResult, HindsightStretch } from '../../api/hindsight.ts';
import { datesIn, formatDay } from '../../components/calendar.ts';
import { ChartFrame } from '../../components/pageChart/ChartFrame.tsx';
import { usePageChart } from '../../components/pageChart/usePageChart.ts';
import { axisRoom, extent, niceTicks, scale } from '../../components/plotScale.ts';
import { useSettingsStore } from '../../store/settingsStore.ts';
import { dayOf } from '../plannerCharts.ts';
import { flow, sum } from '../plannerColumns.ts';
import styles from '../Planner.module.css';
import { percent, shekels, signedShekels } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import { useChartWidth } from '../useChartWidth.ts';
import { YearAxis } from '../YearAxis.tsx';
import own from './Hindsight.module.css';
import { HindsightNames } from './HindsightName.tsx';
import { HindsightGain } from './HindsightGain.tsx';

const CUTS: readonly (readonly [HindsightCut, string])[] = [
  ['deposits', 'Deposit'],
  ['year', 'Year'],
  ['quarter', 'Quarter'],
  ['month', 'Month'],
];
const FIELDS = [
  'since', 'until', 'held', 'start', 'put', 'end', 'profit', 'change', 'real', 'real_change',
] as const; // prettier-ignore

/** A row's share, and that of a year of rows: of the money at its start and what came in. */
const share = (profit: number, base: number) => (base > 0 ? percent(profit / base) : '—');

const COLUMNS: PlannerColumn<HindsightStretch>[] = [
  ['From', (s) => formatDay(s.since)],
  ['Until', (s) => formatDay(s.until), (rows) => formatDay(rows.at(-1)?.until ?? '')],
  ['Held', (s) => <HindsightNames names={s.held} />],
  ['At the start', (s) => shekels(s.start), (rows) => shekels(rows[0]?.start)],
  flow('Put in', (s) => s.put),
  ['At the end', (s) => shekels(s.end), (rows) => shekels(rows.at(-1)?.end)],
  [
    'Net profit',
    (s) => <HindsightGain value={s.profit} />,
    (rows) => <HindsightGain value={sum(rows, (s) => s.profit)} />,
  ],
  [
    'Of the money',
    (s) => percent(s.change),
    (rows) =>
      share(
        sum(rows, (s) => s.profit),
        (rows[0]?.start ?? 0) + sum(rows, (s) => s.put),
      ),
  ],
  [
    'Net profit, real',
    (s) => <HindsightGain value={s.real} />,
    (rows) => <HindsightGain value={sum(rows, (s) => s.real)} />,
  ],
  ['Of the money, real', (s) => percent(s.real_change)],
];

/** The net profit between one deposit and the next, or by calendar period (MX3b): a bar and a row
 *  each, which add up to the plan's whole net profit. */
export function HindsightBetween({ result }: { result: HindsightResult }) {
  const [picked, setCut] = useState<HindsightCut | null>(null);
  // With one deposit there is nothing between deposits: a year each.
  const cut = picked ?? (result.between.deposits.length > 1 ? 'deposits' : 'year');
  const rows = result.between[cut];
  return (
    <>
      <PlannerHeading
        csv="hindsight net profit"
        rows={rows.map((s) => ({ ...s, held: s.held.join(' ') }))}
        fields={FIELDS}
      >
        Net profit between deposits
      </PlannerHeading>
      <div className={own.filters}>
        <PlannerSelect label="By" value={cut} options={CUTS} onChange={setCut} />
      </div>
      <Bars rows={rows} byDeposit={cut === 'deposits'} />
      <p className={styles.note}>
        The money just before the next {cut === 'deposits' ? 'deposit' : 'one'}, less the money at
        the start and what was put in. All of them add up to {signedShekels(result.route.profit)},
        the final sum less everything put in. Real: in shekels of the first deposit’s day.
      </p>
      <PlannerTable
        label="Net profit between deposits"
        columns={COLUMNS}
        rows={rows}
        scroll
        // A year is a row already.
        {...(cut === 'year' ? {} : { dayOf: (s: HindsightStretch) => s.since })}
        yearNote={datesIn('A row a year, by the first day of each, which opens to its rows.')}
      />
    </>
  );
}

const H = 180;
const TOP = 10;
const AXIS = 24;
const RIGHT = 12;
const TICK_PX = 11;

/** A bar a stretch, as wide as its days, up for a profit and down for a loss. */
function Bars({ rows, byDeposit }: { rows: readonly HindsightStretch[]; byDeposit: boolean }) {
  const [box, W] = useChartWidth();
  const textScale = useSettingsStore((s) => s.textScale);
  const [low, high] = extent([0, ...rows.map((s) => s.profit)], 0.06);
  const y = scale([low, high], [H - AXIS, TOP]);
  const ticks = niceTicks(low, high, 4).filter((t) => y(t) > TOP + 6 && y(t) < H - AXIS - 6);
  /** Its days: a period's last day is its own, a deposit's is the next one's. */
  const span = (s: HindsightStretch) =>
    [dayOf(s.since), Math.max(dayOf(s.until) + (byDeposit ? 0 : 1), dayOf(s.since) + 1)] as const;
  const bars = rows.map((s) => ({ s, span: span(s) }));
  const domain = [bars[0]?.span[0] ?? 0, bars.at(-1)?.span[1] ?? 1] as const;
  const view = usePageChart({
    domain,
    data: `${String(rows.length)}|${String(rows.at(-1)?.profit)}`,
    width: W,
    plot: {
      left: axisRoom(ticks.map(shekels), TICK_PX * textScale),
      right: RIGHT,
      top: TOP,
      bottom: AXIS,
    },
  });
  const { plot, x } = view;
  const { hover } = view;
  const over = hover === null ? undefined : bars.findLast((b) => b.span[0] <= hover);
  const read = (over ?? bars.at(-1))?.s;
  return (
    <ChartFrame
      figure={box}
      className={styles.histogram}
      title="Net profit between deposits"
      label={`Net profit of ${String(rows.length)} parts of the plan, from ${formatDay(rows[0]?.since ?? '')} to ${formatDay(rows.at(-1)?.until ?? '')}`}
      width={W}
      height={H}
      plot={plot}
      view={view}
      readout={
        read !== undefined &&
        `${formatDay(read.since)} to ${formatDay(read.until)} · Net profit ${signedShekels(read.profit)} (${percent(read.change)})`
      }
      axes={
        <>
          {ticks.map((value) => (
            <g key={value} className={styles.grid}>
              <line x1={plot.left} x2={W - RIGHT} y1={y(value)} y2={y(value)} />
              <text className={styles.axisTick} x={plot.left - 4} y={y(value) + 4} textAnchor="end">
                {shekels(value)}
              </text>
            </g>
          ))}
          <line className={styles.zero} x1={plot.left} x2={W - RIGHT} y1={y(0)} y2={y(0)} />
          <YearAxis view={view} width={W} y={H - 7} />
        </>
      }
    >
      <g className={styles.marks}>
        {bars.map(({ s, span: [from, to] }) => {
          const wide = x(to) - x(from);
          return (
            <rect
              key={s.since}
              className={s.profit < 0 ? styles.loss : styles.gain}
              data-over={s === over?.s || undefined}
              x={x(from)}
              // A gap between bars, while there is room for one.
              width={Math.max(wide > 4 ? wide - 1 : wide, 1)}
              y={Math.min(y(s.profit), y(0))}
              height={Math.max(Math.abs(y(s.profit) - y(0)), 0.5)}
            />
          );
        })}
      </g>
    </ChartFrame>
  );
}
