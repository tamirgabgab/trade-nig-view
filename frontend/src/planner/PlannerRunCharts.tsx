import { useState } from 'react';

import type { JobProgress } from '../api/jobs.ts';
import type { BreakevenMap, ScenarioResult } from '../api/planner.ts';
import { Button } from '../components/Button.tsx';
import { objectiveLabel } from './objective.ts';
import styles from './Planner.module.css';
import { PlannerBreakevenMap } from './PlannerBreakevenMap.tsx';
import { PlannerError } from './PlannerError.tsx';
import { inline } from './plannerFormat.ts';
import { PlannerLearn } from './PlannerLearn.tsx';
import type { PlannerProblem } from './plannerProblem.tsx';
import { PlannerProgress } from './PlannerProgress.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { PlannerWaterfall } from './PlannerWaterfall.tsx';
import type { Values } from './plannerCharts.ts';

const VALUES: readonly (readonly [Values, string])[] = [
  ['real', 'Real (today’s shekels)'],
  ['nominal', 'Nominal'],
];

/** The breakeven map's request as the page holds it: the map of the plan shown, if drawn. */
export interface MapState {
  result: BreakevenMap | null;
  drawing: boolean;
  error: PlannerProblem | null;
  progress: JobProgress | null;
}

/**
 * The plan as typed, step by step (TY9): each option's waterfall from the money put in to its end
 * value, and the pair's breakeven map, drawn on request in the background. One Values select
 * serves both.
 */
export function PlannerRunCharts({
  result,
  options,
  names,
  map,
  onDraw,
  onCancel,
}: {
  result: ScenarioResult;
  /** Every option's name, A first. */
  options: readonly string[];
  /** The pair's names. */
  names: [string, string];
  map: MapState;
  onDraw: () => void;
  onCancel: () => void;
}) {
  const [values, setValues] = useState<Values>('real');
  const scored = (map.result?.objective ?? 'end_value') !== 'end_value';
  return (
    <>
      <h2 className={styles.heading}>Where the end value comes from</h2>
      <div className={styles.grid}>
        <PlannerSelect label="Values" value={values} options={VALUES} onChange={setValues} />
      </div>
      <PlannerWaterfall steps={result.waterfall.steps} names={options} values={values} />
      <p className={styles.note}>
        From the money each option put in (its own, then the top-ups that match the others) to its
        end value: every cost, tax and gain on the way, the principal repaid being no cost. The
        steps add up to the end value exactly.{' '}
        {values === 'real' &&
          'Real: each amount in shekels of the first day, by the CPI of its date; Inflation is what the end value loses to the CPI since the money went in.'}
      </p>
      <PlannerLearn page="waterfall">The waterfall</PlannerLearn>
      <h2 className={styles.heading}>Breakeven map</h2>
      {map.result === null ? (
        <p className={styles.note}>
          The pair’s difference over every constant yearly appreciation and market return: about 650
          runs of the plan, in the background.
        </p>
      ) : (
        <>
          <PlannerBreakevenMap map={map.result} names={names} values={values} />
          {scored && (
            <p className={styles.note}>
              By {inline(objectiveLabel(map.result.objective))}: the objective is real, so the map
              is real whatever the Values.
            </p>
          )}
          {[...map.result.warnings, ...map.result.assumptions].map((text) => (
            <p key={text} className={styles.note}>
              {text}
            </p>
          ))}
        </>
      )}
      <div className={styles.actions}>
        <Button disabled={map.drawing} onClick={onDraw}>
          {map.drawing ? 'Drawing the map…' : 'Draw the breakeven map'}
        </Button>
        {map.drawing && (
          <PlannerProgress label="Breakeven map" progress={map.progress} onCancel={onCancel} />
        )}
      </div>
      {map.error !== null && <PlannerError problem={map.error} />}
      <PlannerLearn page="breakeven-map">The breakeven map</PlannerLearn>
    </>
  );
}
