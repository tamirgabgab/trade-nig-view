import type { ScenarioResult } from '../api/planner.ts';
import { PlannerStory } from './PlannerStory.tsx';
import { scenarioStory } from './plannerSentence.ts';
import styles from './Planner.module.css';
import { PlannerCards, type PlannerCard } from './PlannerCards.tsx';
import { PlannerExplain } from './PlannerExplain.tsx';
import { inline, percent, points, shekels } from './plannerFormat.ts';
import { PlannerHeading } from './PlannerHeading.tsx';
import { PlannerWorthChart } from './PlannerWorthChart.tsx';
import { datesIn } from '../components/calendar.ts';
import { Button } from '../components/Button.tsx';
import { objectiveLabel, objectiveValue } from './objective.ts';

const NONE = 'None in range';

/** Where an option's end value comes from (all in cash, after every cost and tax). */
function parts(option: ScenarioResult['x']): string {
  const home = option.home ? `the apartment ${shekels(option.home.net_worth)}` : null;
  const account = option.account ? `the account ${shekels(option.account.net_value)}` : null;
  const held = [home, account].filter((part) => part !== null).join(', ');
  return `In cash, after every cost and tax: ${held}, less the bills of the last day. Of the money put in, ${shekels(option.topped_up)} matched the other option.`;
}

/** A world or a history start clicked on a scatter (TY8): its paths, drawn in place of the plan's. */
export interface ClickedPaths {
  label: string;
  paths: ScenarioResult['paths'];
  onBack: () => void;
}

interface ScenarioProps {
  result: ScenarioResult;
  names: [string, string];
  /** The monthly rent of each apartment that has one, for the breakeven rent. */
  rents: number[];
  clicked?: ClickedPaths | null;
}

/** One scenario: what each option is worth at the end, and the breakeven rates. */
export function PlannerScenario({ result, names, rents, clicked = null }: ScenarioProps) {
  const [x, y] = names;
  const paths = clicked?.paths ?? result.paths;
  const b = result.breakeven;
  // A breakeven input is moved in every apartment (or account) there is.
  const two = Boolean(result.x.home && result.y.home);
  const scale = b.rent_scale;
  const cards: PlannerCard[] = [
    ['Put in by each', shekels(result.spent), 'Both options spend it, on the same days'],
    [`${x}: worth at the end`, shekels(result.x.wealth), parts(result.x)],
    [`${y}: worth at the end`, shekels(result.y.wealth), parts(result.y)],
    [`${x} minus ${inline(y)}`, shekels(result.difference)],
    [
      `${x} minus ${inline(y)}, real`,
      shekels(result.difference_real),
      'In shekels of the first day',
    ],
    [`${x}: yearly return`, percent(result.x.xirr), `Real: ${percent(result.x.xirr_real)}`],
    [`${y}: yearly return`, percent(result.y.xirr), `Real: ${percent(result.y.xirr_real)}`],
    [
      `${x}: net worth averaged over time`,
      shekels(result.average.x),
      'The end value when the exit month is drawn evenly up to the end',
    ],
    [`${y}: net worth averaged over time`, shekels(result.average.y)],
  ];
  const o = result.objective;
  if (o.kind !== 'end_value') {
    const label = objectiveLabel(o.kind);
    cards.push(
      [`${x}: ${inline(label)}`, objectiveValue(o.kind, o.x), 'The objective, real'],
      [`${y}: ${inline(label)}`, objectiveValue(o.kind, o.y)],
    );
    if (o.kind !== 'goal') {
      cards.push([
        `${x} minus ${inline(y)}, by the objective`,
        objectiveValue(o.kind, o.difference),
      ]);
    }
  }
  const breakeven: PlannerCard[] = [
    [
      'Apartment appreciation',
      b.appreciation === null ? NONE : `${percent(b.appreciation)} a year`,
      two
        ? 'A constant yearly growth of both apartments’ values alike'
        : 'A constant yearly growth of the apartment’s value',
    ],
    ['Market return', b.market_return === null ? NONE : `${percent(b.market_return)} a year`],
    [
      'Mortgage rates',
      b.mortgage_shift === null ? NONE : `${points(b.mortgage_shift)} points`,
      'Added to the rate of every track',
    ],
    [
      'Rent',
      scale === null ? NONE : `${rents.map((rent) => shekels(rent * scale)).join(' and ')} a month`,
      rents.length > 1 ? 'Both rents multiplied alike' : 'The rent of the first month',
    ],
  ];
  return (
    <>
      <h2 className={styles.heading}>
        {x} against {inline(y)}: {datesIn(result.start)} to {datesIn(result.end)}
      </h2>
      <PlannerStory
        tab="compare"
        sentence={scenarioStory(result, names)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      <div id="planner-compare-worth">
        <PlannerHeading
          csv="net worth"
          rows={[
            ...paths.x.map((p) => ({ option: 'x', ...p })),
            ...paths.y.map((p) => ({ option: 'y', ...p })),
          ]}
          fields={['option', 'date', 'worth']}
        >
          {clicked === null
            ? 'Net worth along the plan'
            : `Net worth along the plan: ${clicked.label}`}
        </PlannerHeading>
      </div>
      {clicked !== null && (
        <div className={styles.actions}>
          <Button onClick={clicked.onBack}>Back to the plan as typed</Button>
          <p className={styles.note}>
            {clicked.label} as the scatter’s point ran it; the cards below are still the plan as
            typed.
          </p>
        </div>
      )}
      <PlannerWorthChart paths={paths} names={names} />
      <p className={styles.note}>
        What each option is worth month by month as the plan runs: the apartment’s value less its
        loan, plus the account at its market value. It is before selling costs and taxes, so it ends
        above the values at the end (the cards below), which are after them.
      </p>
      <PlannerCards cards={cards} />
      <h2 className={styles.heading}>Breakeven rates</h2>
      <PlannerCards cards={breakeven} />
      <p className={styles.note}>
        The value of one input at which the two options{' '}
        {b.objective === 'end_value'
          ? 'end equal'
          : `score equal by ${inline(objectiveLabel(b.objective))}`}
        , everything else as entered. Compare each with what you expect: no forecast is made here.
      </p>
      <PlannerExplain result={result} names={names} />
    </>
  );
}
