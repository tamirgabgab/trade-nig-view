import type { ScenarioResult } from '../api/planner.ts';
import type { ScenarioEffect } from './compare.ts';
import styles from './Planner.module.css';
import { inline, shekels } from './plannerFormat.ts';
import { PlannerRatesChart } from './PlannerRatesChart.tsx';
import { PlannerTable } from './PlannerTable.tsx';

type Row = [name: string, withIt: number, without: number];

/**
 * The comparison with the rate and inflation scenario beside the same one without it (M3, ADR
 * 0093), and the scenario's path beside history's.
 */
export function PlannerScenarioEffect({
  result,
  effect,
  names,
  without,
}: {
  result: ScenarioResult;
  effect: ScenarioEffect;
  names: [string, string];
  /** What runs instead of the scenario, e.g. "assumed inflation of 2.5 % a year". */
  without: string;
}) {
  const [x, y] = names;
  const other = effect.without;
  const rows: Row[] = [
    [`${x}: worth at the end`, result.x.wealth, other.x.wealth],
    [`${y}: worth at the end`, result.y.wealth, other.y.wealth],
    [`${x} minus ${inline(y)}`, result.difference, other.difference],
    [`${x} minus ${inline(y)}, real`, result.difference_real, other.difference_real],
  ];
  return (
    <section aria-labelledby="planner-scenario-effect">
      <h2 id="planner-scenario-effect" className={styles.heading}>
        With and without the rate and inflation scenario
      </h2>
      <PlannerTable
        label="With and without the scenario"
        columns={[
          ['Result', (row: Row) => row[0]],
          ['With the scenario', (row: Row) => shekels(row[1])],
          ['Without the scenario', (row: Row) => shekels(row[2])],
        ]}
        rows={rows}
      />
      <p className={styles.note}>
        Without the scenario: {without}, and each apartment’s own Bank of Israel rate. Real values
        are in shekels of the first day, each by its own index.
      </p>
      <PlannerRatesChart points={effect.path} series="rate" />
      <PlannerRatesChart points={effect.path} series="cpi" />
    </section>
  );
}
