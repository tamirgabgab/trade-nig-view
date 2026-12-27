import { useState } from 'react';

import type { HindsightCut, HindsightResult, HindsightStretch } from '../../api/hindsight.ts';
import { datesIn, formatDay } from '../../components/calendar.ts';
import { dayOf } from '../plannerCharts.ts';
import { flow, sum } from '../plannerColumns.ts';
import styles from '../Planner.module.css';
import { percent, shekels, signedShekels } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import own from './Hindsight.module.css';
import { HindsightBars } from './HindsightBars.tsx';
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
    (rows) => {
      const base = (rows[0]?.start ?? 0) + sum(rows, (s) => s.put);
      return percent(base > 0 ? sum(rows, (s) => s.profit) / base : null);
    },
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
      <HindsightBars
        title="Net profit between deposits"
        label={`Net profit of ${String(rows.length)} parts of the plan, from ${formatDay(rows[0]?.since ?? '')} to ${formatDay(rows.at(-1)?.until ?? '')}`}
        money={shekels}
        bars={rows.map((s) => ({
          from: dayOf(s.since),
          // A period's last day is its own, a deposit's is the next one's.
          to: Math.max(dayOf(s.until) + (cut === 'deposits' ? 0 : 1), dayOf(s.since) + 1),
          value: s.profit,
          text: `${formatDay(s.since)} to ${formatDay(s.until)} · Net profit ${signedShekels(s.profit)} (${percent(s.change)})`,
        }))}
      />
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
