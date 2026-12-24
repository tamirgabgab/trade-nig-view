import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useLedgerGoalPath, type LedgerGoal } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { PlannerBandChart } from '../planner/PlannerBandChart.tsx';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';

const ils = (v: number) => money(v, 'ILS');
const YEAR = 365.25 * 86_400_000;

/** What a goal's accounts leave after tax on the way to its day (RM11, ADR 0247), in the worlds its
 *  odds are counted from: computed when it is opened. */
export function GoalPath({ goal, settings }: { goal: LedgerGoal; settings: readonly unknown[] }) {
  const [mean, setMean] = useState<'history' | 'cautious'>('history');
  // The goal itself is in the key: saved with another amount or deposit, it has another way.
  const { data, error } = useLedgerGoalPath(goal.id, mean === 'cautious', [...settings, goal]);
  const start = Date.parse(data?.days[0] ?? '');
  const highest = Math.max(goal.amount, ...(data?.high ?? []));
  return (
    <div className={styles.section}>
      <SegmentedControl
        label={`Average growth of ${goal.name}`}
        options={[
          { value: 'history', label: 'By history' },
          { value: 'cautious', label: 'Cautious' },
        ]}
        value={mean}
        onChange={setMean}
      />
      {error !== null ? (
        <p className={styles.error} role="alert">
          {errorText(error)}
        </p>
      ) : data === undefined ? (
        <p className={styles.note}>Computing…</p>
      ) : (
        <PlannerBandChart
          label={`The way to ${goal.name}, after tax if sold then`}
          points={data.days.map((day, i) => ({
            year: (Date.parse(day) - start) / YEAR,
            when: formatDay(day),
            value: data.median[i] ?? 0,
            bands: [[data.low[i] ?? 0, data.high[i] ?? 0]],
          }))}
          top={highest * 1.06}
          format={ils}
          legend={['Middle', 'All but one in ten below and one in ten above']}
          reference={{ value: goal.amount, label: `The goal, ${ils(goal.amount)}` }}
        />
      )}
    </div>
  );
}
