import { useState } from 'react';

import { PlannerStory } from './PlannerStory.tsx';
import { simulationStory } from './plannerSentence.ts';
import type { OptionRisk, SimulationResult } from '../api/planner.ts';
import styles from './Planner.module.css';
import { CsvButton } from '../components/CsvButton.tsx';
import { PlannerCards, type PlannerCard } from './PlannerCards.tsx';
import { inline, percent, shekels } from './plannerFormat.ts';
import { PlannerHistogram } from './PlannerHistogram.tsx';
import { PlannerRanking } from './PlannerRanking.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { PlannerTable, type PlannerColumn } from './PlannerTable.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { metShare, objectiveLabel, objectiveValue } from './objective.ts';
import { METHOD_WORDS } from './worlds.ts';
import { PlannerSpread } from './PlannerSpread.tsx';
import { NO_PICK, type ScatterPick } from './plannerCharts.ts';

type Measure = 'wealth_real' | 'wealth' | 'xirr_real' | 'xirr' | 'objective';
const MEASURES: readonly (readonly [Measure, string])[] = [
  ['wealth_real', 'End value, real'],
  ['wealth', 'End value'],
  ['xirr_real', 'Yearly return, real'],
  ['xirr', 'Yearly return'],
];
const DOMINANCE: Record<SimulationResult['dominance'], (x: string, y: string) => string> = {
  x_first: (x, y) => `${x} over ${inline(y)}, first order`,
  y_first: (x, y) => `${y} over ${inline(x)}, first order`,
  x_second: (x, y) => `${x} over ${inline(y)}, second order`,
  y_second: (x, y) => `${y} over ${inline(x)}, second order`,
  equal: () => 'The two are the same',
  none: () => 'Neither dominates',
};
/** The columns of the worlds' file: what each option ends at, world by world. */
const SAMPLES = [
  'x_wealth',
  'y_wealth',
  'x_wealth_real',
  'y_wealth_real',
  'x_xirr',
  'y_xirr',
  'x_xirr_real',
  'y_xirr_real',
  'x_objective',
  'y_objective',
] as const satisfies readonly (keyof SimulationResult['samples'])[];

type Row = [label: string, cell: (risk: OptionRisk) => string, note?: string];
const ROWS: Row[] = [
  ['Median end value, real', (r) => shekels(r.wealth_real.p50)],
  ['5% percentile, real', (r) => shekels(r.wealth_real.p5), 'One world in twenty ends below it'],
  ['CVaR 5%, real', (r) => shekels(r.wealth_real.cvar5), 'The mean of the worst 5% of worlds'],
  ['Ends below the money put in', (r) => percent(r.shortfall)],
  ['Median yearly return, real', (r) => percent(r.xirr_real.p50)],
  ['Regret, mean', (r) => shekels(r.regret_mean), 'What the other option would have added'],
  ['Regret, 95% percentile', (r) => shekels(r.regret_p95)],
  [
    'Certainty equivalent',
    (r) => (r.certainty_equivalent === null ? 'Ruin' : shekels(r.certainty_equivalent)),
    'The sure real end value worth as much as this spread',
  ],
  ['Ends with nothing or a debt', (r) => percent(r.ruin)],
  ['Apartment below its loan at some point', (r) => percent(r.negative_equity)],
  ['A payment above the share of income', (r) => percent(r.stress)],
  ['Worst payment over income, median', (r) => percent(r.stress_median)],
  ['Time the account is below its deposits', (r) => percent(r.under_water)],
  ['Max drawdown, median', (r) => percent(r.drawdown_median)],
  ['Max drawdown, 95% percentile', (r) => percent(r.drawdown_p95)],
  ['Sharpe of the yearly returns', (r) => format(r.sharpe, 'ratio')],
  ['Sortino of the yearly returns', (r) => format(r.sortino, 'ratio')],
];

/** A simulation: who wins, how each option is spread, and the risks on the way. */
export function PlannerSimulation({
  result,
  names,
  options = [],
  pair = [0, 1],
  run,
  pick = NO_PICK,
}: {
  result: SimulationResult;
  names: [string, string];
  /** Every option's name, A first: with three or four, each is ranked and drawn (TY7). */
  options?: readonly string[];
  /** The places of the pair among `options`, A = 0. */
  pair?: readonly [number, number];
  /** The number of the simulation that gave `result`: a new one restarts the handles. */
  run: number;
  /** A click on the scatter: that world's paths (TY8). */
  pick?: ScatterPick;
}) {
  const [x, y] = names;
  const o = result.objective;
  const scored = o.kind !== 'end_value';
  // The objective is a fifth measure, shown first when it is not the end value (TY0).
  const measures: readonly (readonly [Measure, string])[] = scored
    ? [...MEASURES, ['objective', `By the objective: ${inline(objectiveLabel(o.kind))}`]]
    : MEASURES;
  const [measure, setMeasure] = useState<Measure>(scored ? 'objective' : 'wealth_real');
  // At the end value the objective's columns would repeat the real end values: left out.
  const fields = scored ? SAMPLES : SAMPLES.filter((f) => !f.endsWith('_objective'));
  const model = result.market;
  const history = result.history;
  const cards: PlannerCard[] = [
    [`P(${inline(x)} > ${inline(y)})`, percent(result.p_win), 'A tie counts as half'],
    ['Median difference', shekels(result.median_difference), `${x} minus ${inline(y)}`],
    ['Median difference, real', shekels(result.median_difference_real)],
    [
      'Dominance',
      DOMINANCE[result.dominance](x, y),
      'First order: better for everyone who prefers more. Second order: for every risk-averse investor. On the real end values.',
    ],
  ];
  if (scored) {
    const by = `by ${inline(objectiveLabel(o.kind))}`;
    cards.push(
      [`P(${inline(x)} > ${inline(y)}), ${by}`, percent(o.p_win), 'A tie counts as half'],
      o.kind === 'goal'
        ? [
            `${x}: met the goal`,
            metShare(result.samples.x_objective),
            `${y}: ${metShare(result.samples.y_objective)} of the worlds`,
          ]
        : [`Median difference, ${by}`, objectiveValue(o.kind, o.median_difference)],
      [`Dominance, ${by}`, DOMINANCE[o.dominance](x, y)],
    );
  }
  if (model) {
    cards.push([
      'Modelled market',
      `${percent(model.mean)} a year, σ ${percent(model.sd)}`,
      model.estimated ? 'Estimated from the mix’s history' : 'As entered',
    ]);
  }
  if (history) {
    cards.push([
      'History resampled',
      `${format(history.months, 'count')} months`,
      `${datesIn(history.first)} to ${datesIn(history.last)}`,
    ]);
    cards.push([
      'Independent terms in it, about',
      format(history.effective, 'number'),
      'The worlds are many, but they are cut from this much history',
    ]);
  }
  const columns: PlannerColumn<Row>[] = [
    ['Risk', ([label]) => label],
    [x, ([, cell]) => cell(result.x)],
    [y, ([, cell]) => cell(result.y)],
  ];
  const returns = measure.startsWith('xirr');
  const samples = result.samples;
  // Every option's scores are the objective's (the real end value when that is the objective).
  const every =
    options.length > 2 && (measure === 'objective' || (!scored && measure === 'wealth_real'));
  // Returns are shown in percent, so the handles and their fields are in percent too.
  const shown = (values: number[]) => (returns ? values.map((v) => v * 100) : values);
  return (
    <>
      <h2 className={styles.heading}>
        Simulation: {format(result.runs, 'count')} worlds,{' '}
        {METHOD_WORDS[result.method] ?? result.method}
        {/* The seed the worlds were drawn with, so a run can be drawn again (DEF8). */}
        {result.used?.seed != null && `, seed ${format(result.used.seed, 'count')}`}
      </h2>
      <PlannerStory
        tab="compare"
        sentence={simulationStory(result, names)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      <div className={styles.headingRow}>
        <h2 className={styles.heading}>Distribution</h2>
        <CsvButton
          name="simulation samples"
          table={() => ({
            headers: ['world', ...fields],
            rows: samples.x_wealth.map((_, world) => [
              world + 1,
              ...fields.map((field) => samples[field][world] ?? null),
            ]),
          })}
        />
      </div>
      {options.length > 2 && (
        <PlannerRanking names={options} kind={o.kind} ranking={result.ranking} over="worlds" />
      )}
      <div className={styles.grid}>
        <PlannerSelect label="Measure" value={measure} options={measures} onChange={setMeasure} />
      </div>
      <PlannerHistogram
        // New data or another measure: the handles start again at the quartiles.
        key={`${measure}:${String(run)}`}
        samples={
          every
            ? samples.objectives
            : [shown(samples[`x_${measure}`]), shown(samples[`y_${measure}`])]
        }
        names={every ? options : names}
        measure={(measures.find(([id]) => id === measure)?.[1] ?? '').toLowerCase()}
        format={
          returns
            ? (v) => format(v, 'percent')
            : measure === 'objective'
              ? (v) => objectiveValue(o.kind, v)
              : shekels
        }
        step={returns || (measure === 'objective' && o.kind === 'goal') ? 0.1 : 1000}
      />
      <p className={styles.note}>
        The interval is the simulation’s own error: it shrinks with more worlds and ignores how
        little history they are drawn from. Values outside the middle 99% are in the first and the
        last bar.
      </p>
      <PlannerCards cards={cards} />
      <PlannerSpread
        fan={result.fan}
        options={options.length > 0 ? options : names}
        pair={options.length > 0 ? pair : [0, 1]}
        kind={o.kind}
        over="worlds"
        pick={pick}
        points={{
          x: o.kind === 'goal' ? samples.x_wealth_real : samples.x_objective,
          y: o.kind === 'goal' ? samples.y_wealth_real : samples.y_objective,
          colours: [
            ['market_return', 'Market return', samples.market_return, percent],
            ['inflation', 'Inflation', samples.inflation, percent],
          ],
          item: (i) => `World ${format(i + 1, 'count')}`,
        }}
      />
      <h2 className={styles.heading}>The same money in both</h2>
      <PlannerTable
        label="Split"
        columns={[
          [`Share in ${inline(x)}`, (row) => percent(row.weight)],
          ['Median end value, real', (row) => shekels(row.p50)],
          ['5% percentile', (row) => shekels(row.p5)],
          ['CVaR 5%', (row) => shekels(row.cvar5)],
        ]}
        rows={result.split}
      />
      <p className={styles.note}>
        Both options put in the same money, so a split ends at that split of their end values, world
        by world. A middle row whose 5% percentile beats both ends means holding both lowers the
        risk. An indication only: half an apartment cannot be bought.
      </p>
      <h2 className={styles.heading}>Risk</h2>
      <PlannerTable label="Risk" columns={columns} rows={ROWS} scroll />
      <p className={styles.note}>
        Net worth on the way (the apartment’s value less its loan, plus the account’s market value)
        is before any exit cost or tax. Regret, dominance and the certainty equivalent use the real
        end values. Sharpe and Sortino use the net worth’s yearly returns, net of the money put in,
        against zero; a last part of a year is left out.
      </p>
      <PlannerLearn page="risk-metrics">Risk metrics</PlannerLearn>
    </>
  );
}
