import { useState } from 'react';

import type { SimulationResult } from '../api/planner.ts';
import { format } from '../components/formatNumber.ts';
import { objectiveLabel, objectiveValue } from './objective.ts';
import styles from './Planner.module.css';
import { inline, shekels } from './plannerFormat.ts';
import { PlannerHistogram } from './PlannerHistogram.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';

type Measure = 'wealth_real' | 'wealth' | 'xirr_real' | 'xirr' | 'objective';
const MEASURES: readonly (readonly [Measure, string])[] = [
  ['wealth_real', 'End value, real'],
  ['wealth', 'End value'],
  ['xirr_real', 'Yearly return, real'],
  ['xirr', 'Yearly return'],
];

/** How the pair of a comparison is spread, by a measure picked: over a simulation's worlds, or
 *  over the starts of history (MG3). */
export function PlannerDistribution({
  kind,
  sample,
  names,
  every = null,
  run,
  over = 'worlds',
}: {
  /** The objective's: a fifth measure, shown first when it is not the end value (TY0). */
  kind: SimulationResult['objective']['kind'];
  sample: (side: 'x' | 'y', measure: Measure) => readonly number[];
  names: readonly [string, string];
  /** Three or four options: all of them, by the objective's scores (the real end value when that is
   *  the objective). */
  every?: { names: readonly string[]; samples: readonly (readonly number[])[] } | null;
  /** The number of the run the samples are of: a new one restarts the handles. */
  run: number;
  over?: 'worlds' | 'starts';
}) {
  const scored = kind !== 'end_value';
  const measures: typeof MEASURES = scored
    ? [...MEASURES, ['objective', `By the objective: ${inline(objectiveLabel(kind))}`]]
    : MEASURES;
  const [measure, setMeasure] = useState<Measure>(scored ? 'objective' : 'wealth_real');
  const returns = measure.startsWith('xirr');
  // Returns are shown in percent, so the handles and their fields are in percent too.
  const shown = (values: readonly number[]) => (returns ? values.map((v) => v * 100) : values);
  const all = measure === 'objective' || (!scored && measure === 'wealth_real') ? every : null;
  return (
    <>
      <div className={styles.grid}>
        <PlannerSelect label="Measure" value={measure} options={measures} onChange={setMeasure} />
      </div>
      <PlannerHistogram
        // New data or another measure: the handles start again at the quartiles.
        key={`${measure}:${String(run)}`}
        samples={all?.samples ?? [shown(sample('x', measure)), shown(sample('y', measure))]}
        names={all?.names ?? names}
        measure={(measures.find(([id]) => id === measure)?.[1] ?? '').toLowerCase()}
        format={
          returns
            ? (v) => format(v, 'percent')
            : measure === 'objective'
              ? (v) => objectiveValue(kind, v)
              : shekels
        }
        step={returns || (measure === 'objective' && kind === 'goal') ? 0.1 : 1000}
        over={over}
      />
    </>
  );
}
