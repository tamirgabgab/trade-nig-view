import { useState } from 'react';

import type { WaterfallStep } from '../api/planner.ts';
import { KEYS, waterfallRows, type Detail, type Values } from './plannerCharts.ts';
import styles from './Planner.module.css';
import { shekels, signedShekels } from './plannerFormat.ts';
import { PlannerSelect } from './PlannerSelect.tsx';
import { WaterfallChart } from './WaterfallChart.tsx';

const DETAILS: readonly (readonly [Detail, string])[] = [
  ['detailed', 'Detailed'],
  ['grouped', 'Grouped'],
];

/**
 * Every option's way from the money put in to its end value (TY9), all on one axis: a row a step
 * (or a group of steps), and the end value last. The steps add up exactly to it.
 */
export function PlannerWaterfall({
  steps,
  names,
  values,
}: {
  steps: readonly WaterfallStep[];
  names: readonly string[];
  values: Values;
}) {
  const [detail, setDetail] = useState<Detail>('detailed');
  const rows = waterfallRows(steps, values, detail);
  const ends = names.map((_, o) => rows.reduce((sum, row) => sum + (row.amounts[o] ?? 0), 0));
  return (
    <>
      <div className={styles.grid}>
        <PlannerSelect label="Steps" value={detail} options={DETAILS} onChange={setDetail} />
      </div>
      <WaterfallChart
        rows={[...rows, { label: 'End value', amounts: ends, total: true }]}
        names={names}
        title={
          values === 'real'
            ? 'From the money put in to the end value, real'
            : 'From the money put in to the end value'
        }
        label={`From the money put in to the end value: ${names.join(', ')}`}
        money={shekels}
        signedMoney={signedShekels}
        footer={
          <div className={styles.legend}>
            {names.map((name, o) => (
              <span key={name} className={KEYS[o]}>
                {name}
              </span>
            ))}
          </div>
        }
      />
    </>
  );
}
