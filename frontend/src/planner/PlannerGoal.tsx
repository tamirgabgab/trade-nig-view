import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { fetchGoal, type GoalResult, type MarketRequest } from '../api/planner.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerCards, type PlannerCard } from './PlannerCards.tsx';
import { PlannerError } from './PlannerError.tsx';
import { PlannerField } from './PlannerField.tsx';
import { percent, shekels } from './plannerFormat.ts';
import { PlannerLearn } from './PlannerLearn.tsx';
import { problemOf } from './plannerProblem.tsx';

type Solved = Pick<GoalResult['one_off'], 'solutions' | 'ranges'>;

/** The value and the caption of an answer: where the goal starts to be reached, or that it is
 *  reached all along (`always`) or nowhere, and every stretch when there is more than one. */
function answer(
  { solutions, ranges }: Solved,
  show: (value: number) => string,
  always: string,
  under: string,
): [value: string, caption: string] {
  const top = ranges.at(-1)?.high ?? 0;
  if (solutions.length === 0) {
    return ranges.every((r) => r.reached)
      ? [always, under]
      : ['Not reached', `Not at any value up to ${show(top)}`];
  }
  const stretches = ranges
    .filter((r) => r.reached)
    .map((r) => `from ${show(r.low)}${r.high === top ? ' up' : ` to ${show(r.high)}`}`);
  const once = solutions.length === 1 && ranges.at(-1)?.reached;
  return [
    solutions.map(show).join(' or '),
    once ? under : `Reached ${stretches.join(' and ')}. ${under}`,
  ];
}

/** The amounts at a multiple of the typed ones: one amount itself, several as the multiple. */
const times = (typed: readonly number[], each: string) => (value: number) => {
  const [one = 0, ...others] = typed;
  return others.length > 0
    ? `${format(value, 'number')} times each`
    : `${shekels(one * value)}${each}`;
};

const now = (typed: readonly number[]) =>
  typed.length === 1
    ? `Now ${shekels(typed[0])}`
    : `Now ${format(typed.length, 'count')} amounts, ${shekels(typed.reduce((a, b) => a + b, 0))} together`;

function goalCards({ recurring, one_off, rate, reached, net }: GoalResult, goal: number) {
  const cards: PlannerCard[] = [];
  const add = (label: string, [value, caption]: [string, string], note: string) => {
    cards.push([label, value, note, caption]);
  };
  if (recurring !== null) {
    add(
      'Recurring deposits',
      answer(
        recurring,
        times(recurring.typed, ' each'),
        'None needed',
        `${now(recurring.typed)}; the one-off deposits stay`,
      ),
      'The recurring deposits that end at the goal, everything else as typed',
    );
  }
  const beside = recurring === null ? '' : '; the recurring deposits stay';
  add(
    'One-off deposit',
    answer(
      one_off,
      times(one_off.typed, ''),
      'None needed',
      `${one_off.added ? 'On the first day' : now(one_off.typed)}${beside}`,
    ),
    'The one-off deposits that end at the goal, everything else as typed',
  );
  add(
    'Constant yearly return',
    rate === null
      ? ['Not with this rule', 'Buy the dip waits for the mix’s own falls']
      : answer(rate, percent, 'Any return', 'Of the whole mix, in shekels'),
    'The one return, the same every year, at which the deposits as typed end at the goal: before the fees and the tax, all of it growth and no dividends',
  );
  add(
    'First day reached',
    reached === null
      ? ['Not by the end', `The plan ends at ${shekels(net)}`]
      : [
          datesIn(reached),
          net < goal ? `By the end it is back at ${shekels(net)}` : 'Selling that day gives it',
        ],
    'Looked for on every month date of the plan, then on every day of the month before the first one that reaches it',
  );
  return cards;
}

/**
 * What reaches a net goal (CR3): the deposits, a constant return and the first day, on the run's
 * own `request`. Asked for by its button; then it follows each run.
 */
export function PlannerGoal({ request }: { request: MarketRequest }) {
  const goal = usePlannerStore((s) => s.form.goal);
  const update = usePlannerStore((s) => s.update);
  const [asked, setAsked] = useState(0);
  const { data, error, isFetching } = useQuery({
    queryKey: ['planner', 'goal', request, asked],
    queryFn: () => fetchGoal({ ...request, goal: asked }),
    enabled: asked > 0,
  });
  return (
    <>
      <h2 className={styles.heading}>Reaching a goal</h2>
      <form
        className={styles.grid}
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          setAsked(goal);
        }}
      >
        <PlannerField
          label="Goal ₪ net, real"
          text="Goal: net value, real"
          unit="₪"
          kind="money"
          value={goal}
          onChange={(next) => {
            update({ goal: next });
          }}
        />
        <Button type="submit" disabled={isFetching || goal <= 0}>
          {isFetching ? 'Solving…' : 'Find what reaches it'}
        </Button>
      </form>
      {error !== null && <PlannerError problem={problemOf(error)} />}
      {data !== undefined && (
        <>
          <PlannerCards cards={goalCards(data, asked)} />
          <p className={styles.note}>
            For {shekels(asked)} after the tax and the costs, in shekels of the first deposit’s day:{' '}
            {shekels(data.nominal)} in shekels of the end. The plan as typed ends at{' '}
            {shekels(data.net)}. Each card changes one thing and keeps the rest. A goal reached only
            between two month dates is not seen.
          </p>
          <PlannerLearn page="reaching-a-goal">Reaching a goal</PlannerLearn>
        </>
      )}
    </>
  );
}
