import { useState } from 'react';

import { PlannerStory } from './PlannerStory.tsx';
import { withdrawManyStory } from './plannerSentence.ts';
import type {
  WithdrawBound,
  WithdrawManyResult,
  WithdrawTargets,
  WithdrawVehicle,
} from '../api/planner.ts';
import type { WithdrawSettings } from '../store/plannerStore.ts';
import panel from '../components/IndicatorSettingsPanel.module.css';
import styles from './Planner.module.css';
import { PlannerBandChart } from './PlannerBandChart.tsx';
import { PlannerCards, type PlannerCard } from './PlannerCards.tsx';
import { inline, plainPercent, shekels, yearsNumber } from './plannerFormat.ts';
import { metShare, objectiveLabel, objectiveValue, type ObjectiveKind } from './objective.ts';
import { PlannerHeading } from './PlannerHeading.tsx';
import { PlannerTable, type PlannerColumn } from './PlannerTable.tsx';
import { PlannerWithdrawHistogram } from './PlannerWithdrawHistogram.tsx';
import { quantile } from './sampleStats.ts';
import { leftValues, yearsBetween } from './withdraw.ts';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { WITHDRAW_METHOD_WORDS } from './worlds.ts';
import { Button } from '../components/Button.tsx';

/** Objectives on the net worth, which the start is a mark for. */
const WORTH: readonly ObjectiveKind[] = ['average', 'drawdown'];
const ALTERNATIVES: Record<WithdrawVehicle['kind'], string> = {
  account: 'The plain account',
  study_fund: 'A study fund',
  provident_fund: 'An investment provident fund',
};

/** A target rule's targets that last, in words. */
const targetsText = (t: WithdrawTargets) =>
  t.smallest === null
    ? 'None'
    : `${shekels(t.smallest)} to ${t.largest === null ? 'any higher' : shekels(t.largest)}`;

/**
 * One withdrawal plan over many realizations (the starts of history, or simulated worlds): how
 * often it lasts, what is left as a histogram, the share still paying or the income over the
 * years, and the same at the two bounds of the tax.
 */
export function PlannerWithdrawMany({
  result,
  rule,
  home,
  option,
  findSustainable,
}: {
  result: WithdrawManyResult;
  /** The rule the plan was run with. */
  rule: WithdrawSettings['rule'];
  /** It was run with an apartment. */
  home: boolean;
  /** "Option A" while the two options are apart. */
  option?: string | undefined;
  /** Both phases: run again with each vehicle's sustainable amount (absent while running). */
  findSustainable?: (() => void) | undefined;
}) {
  const fixed = rule === 'fixed';
  const target = rule === 'target';
  // A rule that owes a month can fail: a fixed amount, a target's (TY1), guardrails' (TY2).
  const ends = rule === 'fixed' || rule === 'target' || rule === 'guardrails';
  const [asPercent, setAsPercent] = useState(true);
  const [real, setReal] = useState(true);
  const { realizations, bounds, count, start_worth: start, evidence, market, drawn } = result;
  const vehicles = result.vehicles ?? [];
  // Both phases (M6): every realization's own lots, so the tax is known and has no bounds.
  const lots = bounds.length === 0;
  const account = vehicles[0];
  const entered: WithdrawBound =
    lots && account !== undefined
      ? {
          cost_share: 1,
          lasts: account.lasts,
          left_real: account.left_real,
          taken_real: account.taken_real,
          lowest_net_real: quantile(
            realizations.map((r) => r.lowest_net_real).sort((a, b) => a - b),
            0.5,
          ),
        }
      : (bounds[1] as WithdrawBound);
  const floor = lots ? entered : (bounds[0] as WithdrawBound);
  const ceiling = lots ? entered : (bounds[2] as WithdrawBound);
  const windows = result.method === 'windows';
  const noun = windows ? 'starts' : 'worlds';
  const years = yearsNumber(result.months / 12);
  const termYears = yearsNumber((evidence.term_months ?? result.months) / 12);
  // The withdrawals' shekels: of their first day, the switch day with both phases.
  const day = lots ? 'the switch day' : 'the first day';
  // Where the drawn months begin, when every realization has the same first one.
  const marker =
    drawn?.first == null || result.switch == null
      ? undefined
      : yearsBetween(result.switch, drawn.first);
  const fade =
    drawn == null
      ? {}
      : { marker, drawnLegend: `Lighter: the share of the ${noun} drawn there, not history` };
  const drawdowns = realizations.map((r) => r.drawdown).sort((a, b) => a - b);
  const { values, ranOut } = leftValues(realizations, start, {
    percent: asPercent,
    real,
    all: home,
  });
  const what = home ? 'net worth (the account and the apartment, sold)' : 'account';
  const scores = realizations.map((r) => r.objective);

  const cards: PlannerCard[] = [
    ...(ends || entered.lasts < 1
      ? ([
          [
            'Lasts in',
            plainPercent(entered.lasts),
            `${lots ? 'Each from its own lots' : `At the tax bounds: ${plainPercent(floor.lasts)} to ${plainPercent(ceiling.lasts)}`}. ${target ? 'One lasts when no month fails: none asks more than the cap, ends below the floor or goes unpaid' : 'One lasts when its last month is paid in full'}`,
            `of the ${format(count, 'count')} ${noun}`,
          ],
        ] satisfies PlannerCard[])
      : []),
    ...(result.targets == null
      ? []
      : ([
          [
            'Targets that last',
            targetsText(result.targets),
            `Each lasts in at least ${format(result.targets.target_pct, 'percent')} of the ${noun}, at the cost share entered: a lower target withdraws more and empties the account, a higher one asks for more injections than the cap`,
          ],
        ] satisfies PlannerCard[])),
    ...(result.injections == null
      ? []
      : ([
          [
            'Injected, median',
            shekels(result.injections.median),
            `In shekels of ${day}. ${plainPercent(result.injections.share)} of the ${noun} inject at least once; the 95th percentile is ${shekels(result.injections.p95)}, the largest month ${shekels(result.injections.largest)}, the median ${format(result.injections.months, 'number')} months injecting`,
          ],
        ] satisfies PlannerCard[])),
    ...(result.sustainable === null
      ? []
      : ([
          [
            'Sustainable amount',
            shekels(result.sustainable.amount),
            `The largest monthly amount that lasts in at least ${format(result.sustainable.target_pct, 'percent')} of the ${noun}, at the cost share entered`,
          ],
        ] satisfies PlannerCard[])),
    ...(ends || result.horizon < result.months
      ? ([
          [
            'Horizon',
            `${yearsNumber(result.horizon / 12)} years`,
            `The longest term the share set as Sustainable: lasts in of the ${noun} pays through, of the plan’s ${years}`,
          ],
        ] satisfies PlannerCard[])
      : []),
    ...(result.capital == null
      ? []
      : ([
          [
            'Capital needed',
            result.capital.amount === null ? 'None' : shekels(result.capital.amount),
            result.capital.amount === null
              ? 'No capital up to ₪1 trillion lasts in the share asked'
              : `The smallest starting capital that lasts in at least ${format(result.capital.target_pct, 'percent')} of the ${noun}, at the cost share entered`,
          ],
        ] satisfies PlannerCard[])),
    ...(fixed
      ? []
      : ([
          [
            'Median lowest month, real',
            shekels(entered.lowest_net_real),
            `The smallest monthly income of each of the ${noun}, in shekels of ${day}${lots ? '' : `; at the tax bounds ${shekels(floor.lowest_net_real)} to ${shekels(ceiling.lowest_net_real)}`}`,
          ],
        ] satisfies PlannerCard[])),
    [
      'Median left',
      plainPercent(entered.left_real / start),
      `${shekels(entered.left_real)} in shekels of ${day}, of the ${shekels(start)} ${lots ? 'the median switch handed over' : 'there was'}: the ${what}. Over all the ${noun}, the ones that ran out included`,
    ],
    ['Median taken, real', shekels(entered.taken_real), `Net, in shekels of ${day}`],
    [
      'Median worst fall',
      plainPercent(quantile(drawdowns, 0.5)),
      `The deepest fall of the net worth from its peak, in shekels of ${day}`,
    ],
    ...(evidence.independent === null
      ? []
      : ([
          [
            'Independent terms, about',
            format(evidence.independent, 'number'),
            `Separate terms of ${termYears} years in the history used`,
          ],
        ] satisfies PlannerCard[])),
  ];
  const columns: PlannerColumn<[string, WithdrawBound]>[] = [
    ['Cost share', ([label]) => label],
    ['Lasts in', ([, b]) => plainPercent(b.lasts)],
    ['Median left, real', ([, b]) => shekels(b.left_real)],
    ['Median taken, real', ([, b]) => shekels(b.taken_real)],
    ['Median lowest month, real', ([, b]) => shekels(b.lowest_net_real)],
  ];
  const vehicleColumns: PlannerColumn<WithdrawVehicle>[] = [
    ['Money in', (v) => ALTERNATIVES[v.kind]],
    ...(ends || vehicles.some((v) => v.lasts < 1)
      ? ([['Lasts in', (v) => plainPercent(v.lasts)]] satisfies PlannerColumn<WithdrawVehicle>[])
      : []),
    ['Median left, real', (v) => shekels(v.left_real)],
    ['Median taken, real', (v) => shekels(v.taken_real)],
    ['On the switch day', (v) => shekels(v.switch_value)],
    ['Sold that day, net', (v) => shekels(v.switch_net)],
    ...(fixed
      ? ([
          ['Sustainable amount', (v) => shekels(v.sustainable)],
        ] satisfies PlannerColumn<WithdrawVehicle>[])
      : []),
    ...(target
      ? ([
          ['Targets that last', (v) => (v.targets == null ? '' : targetsText(v.targets))],
        ] satisfies PlannerColumn<WithdrawVehicle>[])
      : []),
  ];
  const first = realizations[0]?.start ?? '';
  const last = realizations.at(-1)?.start ?? '';

  return (
    <>
      <h2 className={styles.heading}>
        {option === undefined ? '' : `${option}, `}
        {windows
          ? `History: ${format(count, 'count')} starts, ${datesIn(first)} to ${datesIn(last)}`
          : `Simulation: ${format(count, 'count')} worlds, ${WITHDRAW_METHOD_WORDS[result.method] ?? result.method}`}
        {lots ? ', both phases' : ''}
      </h2>
      <PlannerStory
        tab="withdraw"
        sentence={withdrawManyStory(result, entered.lasts, entered.left_real)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      {ends ? (
        <>
          <h2 className={styles.heading}>Still paying, by year</h2>
          <PlannerBandChart
            label={`The share of the ${noun} still paying, over ${years} years`}
            points={result.survival.map((p) => ({
              year: p.month / 12,
              value: p.share,
              bands: lots ? [] : [[p.floor, p.ceiling]],
            }))}
            top={1.06}
            format={plainPercent}
            legend={[
              `The share of the ${noun} still paying in full`,
              ...(lots ? [] : ['Between the tax bounds (cost share 0% to 100%)']),
            ]}
            drawn={drawn == null ? undefined : result.survival.map((p) => p.drawn_share)}
            {...fade}
          />
        </>
      ) : (
        // A plan of one year has one point: no line to draw.
        result.income.length > 1 && (
          <>
            <h2 className={styles.heading}>The income, by year</h2>
            <PlannerBandChart
              label={`The monthly income by year, over ${format(count, 'count')} ${noun}`}
              points={result.income.map((y) => ({
                year: y.year,
                value: y.p50,
                bands: [
                  [y.p5, y.p95],
                  [y.p25, y.p75],
                ],
              }))}
              format={shekels}
              legend={[
                `The median monthly income of the year, in shekels of ${day}`,
                `Nine in ten of the ${noun}, and the middle half`,
              ]}
              drawn={drawn == null ? undefined : result.income.map((y) => y.drawn_share)}
              {...fade}
            />
          </>
        )
      )}
      <PlannerCards cards={cards} />
      {evidence.independent !== null && (
        <p className={styles.note}>
          {windows
            ? `The ${format(count, 'count')} starts overlap, so they`
            : `The worlds are cut from ${format(evidence.history_months ?? 0, 'count')} months of history, which`}{' '}
          hold only about {format(evidence.independent, 'number')} separate terms of {termYears}{' '}
          years: read every share here with that in mind.
        </p>
      )}
      {drawn != null && <p className={styles.note}>{drawn.note}</p>}
      {market !== null && (
        <p className={styles.note}>
          The market is a model: it grows {format(market.mean_pct, 'percent')} a year with a
          volatility of {format(market.sd_pct, 'percent')}
          {market.estimated ? ', both estimated from the mix’s history' : ''}. Real markets fall
          harder than a model of this kind does.
        </p>
      )}
      {result.before !== null && result.before !== undefined && (
        <p className={styles.note}>Earlier starts cannot run: {datesIn(result.before)}.</p>
      )}
      {result.after !== null && result.after !== undefined && (
        <p className={styles.note}>Later starts cannot run: {datesIn(result.after)}.</p>
      )}
      {!lots && (
        <>
          <h2 className={styles.heading}>The tax, between its two bounds</h2>
          <PlannerTable
            label={`Tax bounds over the ${noun}`}
            columns={columns}
            rows={[
              ['0%: everything sold is gain', floor],
              [`${plainPercent(entered.cost_share)}: as entered`, entered],
              ['100%: only growth is gain', ceiling],
            ]}
          />
        </>
      )}
      {vehicles.length > 1 && (
        <>
          <PlannerHeading
            csv={`withdrawal vehicles over the ${noun}`}
            rows={vehicles}
            fields={[
              'kind',
              'lasts',
              'left_real',
              'taken_real',
              'switch_value',
              'switch_net',
              'sustainable',
            ]}
          >
            Each vehicle alone, from the same deposits
          </PlannerHeading>
          <PlannerTable
            label={`Each vehicle over the ${noun}`}
            columns={vehicleColumns}
            rows={vehicles}
          />
          <p className={styles.note}>
            Medians over the {noun}. On the switch day: what each holds, and what selling it all
            that day would leave after tax and costs.
          </p>
          {ends &&
            findSustainable !== undefined &&
            vehicles[1]?.sustainable == null &&
            vehicles[1]?.targets == null && (
              <Button onClick={findSustainable}>
                {fixed
                  ? 'Find each vehicle’s sustainable amount'
                  : 'Find each vehicle’s targets that last'}
              </Button>
            )}
        </>
      )}
      <h2 className={styles.heading}>What is left at the end</h2>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={asPercent}
          onChange={(event) => {
            setAsPercent(event.target.checked);
          }}
        />
        As a percent of the start
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={real}
          onChange={(event) => {
            setReal(event.target.checked);
          }}
        />
        In shekels of {day}
      </label>
      <PlannerWithdrawHistogram
        values={values}
        // With an apartment the ones that ran out still hold its worth: they are in the bars.
        ranOut={home ? 0 : ranOut}
        start={asPercent ? 1 : start}
        noun={noun}
        unit={`${asPercent ? 'as a percent of the start' : 'in shekels'}${real ? ` (of ${day})` : ''}`}
        format={asPercent ? plainPercent : shekels}
      />
      <p className={styles.note}>
        Each bar counts the {noun} whose {what} ends in its range
        {ranOut === 0
          ? ''
          : home
            ? `; the ${format(ranOut, 'count')} that ran out still hold the apartment’s worth, and are among the bars`
            : '; those that ran out are the bar apart, on the same scale'}
        .{' '}
        {lots
          ? 'Each from its own lots; a percent is of what its own switch handed over.'
          : `At the cost share entered (${plainPercent(entered.cost_share)}).`}
      </p>
      {result.objective !== 'end_value' && (
        <>
          <h2 className={styles.heading}>
            By the objective: {inline(objectiveLabel(result.objective))}
          </h2>
          {result.objective === 'goal' ? (
            <p className={styles.note}>
              {metShare(scores)} of the {noun} met the goal: a real end value at least the goal
              entered, or what there was on the first day.
            </p>
          ) : (
            <PlannerWithdrawHistogram
              values={scores}
              ranOut={0}
              // A worth's objective is measured against the start; an income's has none.
              start={WORTH.includes(result.objective) ? start : undefined}
              noun={noun}
              what="The objective"
              unit={`in shekels of ${day}${result.objective === 'slope' ? ' a year' : ''}`}
              format={(v) => objectiveValue(result.objective, v)}
            />
          )}
        </>
      )}
      <PlannerHeading
        csv={`withdrawal ${noun}`}
        rows={realizations}
        fields={[
          'start',
          'left',
          'left_real',
          'taken_real',
          'tax',
          'depleted_month',
          'lowest_net_real',
          'drawdown',
          'home_sold_month',
          ...(target ? (['injected_real'] as const) : []),
          ...(lots ? (['switch_value', 'first_drawn', 'drawn_share', 'source'] as const) : []),
        ]}
      >
        {`Each of the ${format(count, 'count')} ${noun}, as a file`}
      </PlannerHeading>
      {drawn != null &&
        (ends ? (
          <PlannerHeading
            csv={`withdrawal still paying over the ${noun}`}
            rows={result.survival}
            fields={['month', 'share', 'drawn_share', 'source']}
          >
            The share still paying, with what is drawn, as a file
          </PlannerHeading>
        ) : (
          <PlannerHeading
            csv={`withdrawal income over the ${noun}`}
            rows={result.income}
            fields={['year', 'p5', 'p25', 'p50', 'p75', 'p95', 'drawn_share', 'source']}
          >
            The income by year, with what is drawn, as a file
          </PlannerHeading>
        ))}
    </>
  );
}
