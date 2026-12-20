import type { ModelRisk, ModelRiskRow } from '../api/planner.ts';
import { format } from '../components/formatNumber.ts';
import styles from './Planner.module.css';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerStory } from './PlannerStory.tsx';
import { PlannerTable, type PlannerColumn } from './PlannerTable.tsx';
import { plainPercent, shekels } from './plannerFormat.ts';
import { objectiveValue } from './objective.ts';
import { RISK_WORDS } from './worlds.ts';

const NONE = '—';
const share = (v: number | null) => (v === null ? NONE : plainPercent(v));
/** A spread of shares, in percentage points. */
const spreadOf = (v: number | null) => (v === null ? NONE : `${format(v * 100, 'number')} points`);

/**
 * One withdrawal plan on every way of drawing the worlds, side by side (TY11): how far the
 * answer hangs on the assumption behind the worlds, not only on the worlds drawn. The last row
 * (null) is the spread over the methods that ran.
 */
export function PlannerWithdrawModelRisk({ result }: { result: ModelRisk }) {
  const { spread } = result;
  const score = (v: number | null) => (v === null ? NONE : objectiveValue(result.objective, v));
  const scores: PlannerColumn<ModelRiskRow | null>[] =
    result.objective === 'goal'
      ? [['Goal met', (r) => (r === null ? spreadOf(spread.met) : share(r.met))]]
      : [
          ['P10', (r) => (r === null ? '' : score(r.p10))],
          ['P50', (r) => score(r === null ? spread.p50 : r.p50)],
          ['P90', (r) => (r === null ? '' : score(r.p90))],
        ];
  const columns: PlannerColumn<ModelRiskRow | null>[] = [
    [
      'Method',
      (r) =>
        r === null
          ? 'Spread: the largest less the smallest'
          : `${RISK_WORDS[r.method] ?? r.method}${r.planned ? ' (the plan’s)' : ''}`,
    ],
    ['P(success)', (r) => (r === null ? spreadOf(spread.lasts) : share(r.lasts))],
    ...scores,
    ['Median left, real', (r) => shekels(r === null ? spread.left_real : r.left_real)],
    ['Note', (r) => (r === null ? '' : (r.error ?? r.note ?? ''))],
  ];
  return (
    <>
      <h2 className={styles.heading}>Model risk: the same plan on every method</h2>
      <PlannerStory
        tab="withdraw"
        sentence={result.sentence}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      <PlannerTable
        label="Model risk: the same plan on every method"
        columns={columns}
        rows={[...result.rows, null]}
      />
      <PlannerLearn page="simulated-worlds">Model risk</PlannerLearn>
    </>
  );
}
