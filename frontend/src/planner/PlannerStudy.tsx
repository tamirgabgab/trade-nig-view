import type { StudyResult } from '../api/planner.ts';
import { PlannerStory } from './PlannerStory.tsx';
import { studyStory } from './plannerSentence.ts';
import styles from './Planner.module.css';
import { PlannerCards, type PlannerCard } from './PlannerCards.tsx';
import { PlannerDistribution } from './PlannerDistribution.tsx';
import { PlannerHeading } from './PlannerHeading.tsx';
import { inline, percent, shekels } from './plannerFormat.ts';
import { PlannerRanking } from './PlannerRanking.tsx';
import { PlannerWinMap } from './PlannerWinMap.tsx';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { metShare, objectiveLabel, objectiveValue } from './objective.ts';
import { PlannerSpread } from './PlannerSpread.tsx';
import type { ScatterPick } from './plannerCharts.ts';

/** The same scenario over every start history allows, and the win map; with three or four
 *  options (`options`, A first), every option ranked too; the fan and the scatter (TY8), whose
 *  point shows that start's paths (`pick`). */
export function PlannerStudy({
  result,
  names,
  options = [],
  pair,
  run,
  pick,
}: {
  result: StudyResult;
  names: [string, string];
  options?: readonly string[];
  /** The places of the pair among `options`, A = 0. */
  pair: readonly [number, number];
  /** The number of the run that gave `result`: a new one restarts the histogram's handles. */
  run: number;
  pick: ScatterPick;
}) {
  const [x, y] = names;
  const s = result.summary;
  const cards: PlannerCard[] = [
    [
      'Windows',
      format(s.windows, 'count'),
      `Starts from ${datesIn(s.first)} to ${datesIn(s.last)}`,
    ],
    [
      'Independent terms, about',
      format(s.effective, 'number'),
      'Overlapping windows share most of their history: this is how many separate terms it holds',
    ],
    [`P(${inline(x)} > ${inline(y)})`, percent(s.p_win), 'A tie counts as half'],
    ['Median difference', shekels(s.median_difference), `${x} minus ${inline(y)}`],
    ['Median difference, real', shekels(s.median_difference_real), 'In shekels of each start'],
    [`${x}: median yearly return`, percent(s.x_xirr), `Real: ${percent(s.x_xirr_real)}`],
    [`${y}: median yearly return`, percent(s.y_xirr), `Real: ${percent(s.y_xirr_real)}`],
  ];
  const o = s.objective;
  if (o.kind !== 'end_value') {
    const by = `by ${inline(objectiveLabel(o.kind))}`;
    cards.push([`P(${inline(x)} > ${inline(y)}), ${by}`, percent(o.p_win), 'A tie counts as half']);
    cards.push(
      o.kind === 'goal'
        ? [
            `${x}: met the goal`,
            metShare(result.windows.map((w) => w.x_objective)),
            `${y}: ${metShare(result.windows.map((w) => w.y_objective))} of the windows`,
          ]
        : [`Median difference, ${by}`, objectiveValue(o.kind, o.median_difference)],
    );
  }
  return (
    <>
      <PlannerHeading
        csv="history windows"
        rows={result.windows}
        fields={[
          'start',
          'x_wealth',
          'y_wealth',
          'x_xirr',
          'y_xirr',
          ...(o.kind === 'end_value' ? [] : (['x_objective', 'y_objective'] as const)),
        ]}
      >
        History: {s.windows} starts, {datesIn(s.first)} to {datesIn(s.last)}
      </PlannerHeading>
      <PlannerStory
        tab="compare"
        sentence={studyStory(result, names)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      {options.length > 2 && (
        <PlannerRanking names={options} kind={o.kind} ranking={result.ranking} over="starts" />
      )}
      <h2 className={styles.heading}>Distribution over the starts</h2>
      <PlannerDistribution
        kind={o.kind}
        sample={(side, measure) => result.windows.flatMap((w) => w[`${side}_${measure}`] ?? [])}
        names={names}
        every={
          options.length > 2
            ? {
                names: options,
                samples: options.map((_, i) =>
                  result.windows.flatMap((w) => w.objectives[i] ?? []),
                ),
              }
            : null
        }
        run={run}
        over="starts"
      />
      <p className={styles.note}>
        The share of the starts, not a chance: {format(s.windows, 'count')} of them hold only about{' '}
        {format(s.effective, 'number')} separate terms. Values outside the middle 99% are in the
        first and the last bar.
      </p>
      <PlannerSpread
        fan={result.fan}
        options={options.length > 0 ? options : names}
        pair={options.length > 0 ? pair : [0, 1]}
        kind={o.kind}
        over="starts"
        pick={pick}
        points={{
          x: result.windows.map((w) => (o.kind === 'goal' ? w.x_wealth_real : w.x_objective)),
          y: result.windows.map((w) => (o.kind === 'goal' ? w.y_wealth_real : w.y_objective)),
          colours: [
            ['market_return', 'Market return', result.windows.map((w) => w.market_return), percent],
            ['inflation', 'Inflation', result.windows.map((w) => w.inflation), percent],
            [
              'start',
              'Start year',
              result.windows.map((w) => Number(w.start.slice(0, 4))),
              (year) => String(Math.round(year)),
            ],
          ],
          item: (i) => `The start of ${datesIn(result.windows[i]?.start ?? '')}`,
        }}
      />
      <h2 className={styles.heading}>Win map</h2>
      <PlannerWinMap map={result.win_map} names={names} options={options} />
      <PlannerCards cards={cards} />
      <p className={styles.note}>
        The {format(s.windows, 'count')} windows overlap: only about {format(s.effective, 'number')}{' '}
        independent terms of {Math.round(result.months / 12)} years, so read the probability with
        care. Every window uses the same amounts and rent; the betterment tax’s linear rule is off.
      </p>
      {result.before !== null && (
        <p className={styles.note}>Earlier starts cannot run: {datesIn(result.before)}.</p>
      )}
      {result.after !== null && (
        <p className={styles.note}>Later starts cannot run: {datesIn(result.after)}.</p>
      )}
    </>
  );
}
