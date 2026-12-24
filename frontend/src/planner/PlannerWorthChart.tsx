import type { ScenarioResult } from '../api/planner.ts';
import { PlannerLinesChart } from './PlannerLinesChart.tsx';

type Path = ScenarioResult['paths']['x'];

const worth = (path: Path) => path.map((p) => ({ date: p.date, value: p.worth }));

/**
 * Each option's net worth along the plan as it runs (its apartment's value less the loan, plus
 * its account's market value; before any exit cost or tax), next to the lead chart's what-if
 * exits: for two market accounts, their two paths.
 */
export function PlannerWorthChart({
  paths,
  names,
}: {
  paths: ScenarioResult['paths'];
  names: [string, string];
}) {
  return (
    <PlannerLinesChart
      title="Net worth along the plan"
      lines={[
        { name: names[0], path: worth(paths.x) },
        { name: names[1], path: worth(paths.y) },
      ]}
    />
  );
}
