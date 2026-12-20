import type { FanResult } from '../api/planner.ts';
import { objectiveLabel, objectiveValue, type ObjectiveKind } from './objective.ts';
import styles from './Planner.module.css';
import { PlannerError } from './PlannerError.tsx';
import { PlannerFanChart } from './PlannerFanChart.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { inline, shekels } from './plannerFormat.ts';
import { PlannerOddsChart } from './PlannerOddsChart.tsx';
import { PlannerScatter } from './PlannerScatter.tsx';
import type { ScatterPick, ScatterPoints } from './plannerCharts.ts';

/**
 * How the realizations spread month by month and at the end (TY8): every option's net worth fan,
 * the pair's P(A > B) month by month (with three or four options, each one's P(best) too), and the
 * scatter of the pair's scores, whose point shows its paths.
 */
export function PlannerSpread({
  fan,
  options,
  pair,
  kind,
  points,
  pick,
  over,
}: {
  fan: FanResult;
  options: readonly string[];
  pair: readonly [number, number];
  /** The chosen objective. */
  kind: ObjectiveKind;
  points: ScatterPoints;
  pick: ScatterPick;
  over: 'worlds' | 'starts';
}) {
  const names = [options[pair[0]] ?? '', options[pair[1]] ?? ''] as const;
  // A goal scores 0 or 1: its scatter would be four piles, so it shows the real end values.
  const met = kind === 'goal';
  const format = (v: number) => (met ? shekels(v) : objectiveValue(kind, v));
  const by = fan.by === kind ? inline(objectiveLabel(kind)) : 'the real net worth';
  return (
    <>
      <h2 className={styles.heading}>Net worth by month</h2>
      <PlannerFanChart fan={fan} names={options} pair={pair} />
      <p className={styles.note}>
        Each option’s real net worth across the {over}, month by month from each one’s start: the
        apartment’s value less its loan plus the account, before selling costs and taxes; the last
        month is the end value, after them.
      </p>
      <PlannerOddsChart
        title={`P(${inline(names[0])} > ${inline(names[1])}) by month`}
        months={fan.months}
        lines={[
          { name: `P(${inline(names[0])} > ${inline(names[1])})`, values: fan.lead, ink: pair[0] },
        ]}
      />
      {options.length > 2 && (
        <PlannerOddsChart
          title="P(best) by month"
          months={fan.months}
          lines={options.map((name, o) => ({
            name: `${name}: P(best)`,
            values: fan.best[o] ?? [],
            ink: o,
          }))}
        />
      )}
      <p className={styles.note}>
        {fan.by === kind
          ? `By ${by}, as if the plan ended that month (before exit costs); a tie counts as half.`
          : `By ${by}: a ${inline(objectiveLabel(kind))} has no value until the end, so the odds follow the real net worth, and the last month is the end value’s P(${inline(names[0])} > ${inline(names[1])}), not the objective’s. A tie counts as half.`}
      </p>
      <PlannerLearn page="net-worth-fan">The net worth fan</PlannerLearn>
      <h2 className={styles.heading}>
        {names[0]} against {inline(names[1])}, one point each
      </h2>
      <PlannerScatter
        x={points.x}
        y={points.y}
        names={names}
        measure={
          met || kind === 'end_value' ? 'End value, real' : `By ${inline(objectiveLabel(kind))}`
        }
        format={format}
        colours={points.colours}
        item={points.item}
        picked={pick.picked}
        onPick={pick.onPick}
      />
      {pick.error !== null && <PlannerError problem={pick.error} />}
      <p className={styles.note}>
        {met
          ? 'A goal is met or missed, so each point is the two real end values.'
          : `Each point is the two options’ ${inline(objectiveLabel(kind))}.`}{' '}
        Click one to see its net worth along the plan above, in place of the plan as typed.
      </p>
      <PlannerLearn page="outcome-scatter">The outcome scatter</PlannerLearn>
    </>
  );
}
