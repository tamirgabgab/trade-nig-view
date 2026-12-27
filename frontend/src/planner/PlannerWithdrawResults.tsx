import { useState } from 'react';

import { PlannerStory } from './PlannerStory.tsx';
import { withdrawStory } from './plannerSentence.ts';
import type { WithdrawResult, WithdrawSummary } from '../api/planner.ts';
import panel from '../components/IndicatorSettingsPanel.module.css';
import styles from './Planner.module.css';
import { PlannerCards, type PlannerCard } from './PlannerCards.tsx';
import { whereReached } from './plannerBreakevens.ts';
import { percent, plainPercent, shekels, span } from './plannerFormat.ts';
import { PlannerHeading } from './PlannerHeading.tsx';
import { PlannerTable, type PlannerColumn } from './PlannerTable.tsx';
import { PlannerWithdrawChart } from './PlannerWithdrawChart.tsx';
import { byYear, type WithdrawYear } from './withdraw.ts';
import { datesIn } from '../components/calendar.ts';
import { objectiveLabel, objectiveValue } from './objective.ts';
import type { WithdrawSettings } from '../store/plannerStore.ts';

const SALE = {
  planned: 'On the date set',
  empty: 'When the account could not pay the month',
  forced: 'Forced: the account could not pay its costs',
} as const;

/** What became of the apartment in one run. */
const fate = (b: WithdrawSummary) =>
  b.home_sale === null
    ? 'Kept'
    : `${b.home_sale === 'forced' ? 'Forced sale' : 'Sold'} on ${datesIn(b.home_sold_on ?? '')}`;

const YEARS: PlannerColumn<WithdrawYear>[] = [
  [
    'Year',
    (y) => (y.months === 12 ? String(y.year) : `${String(y.year)} (${String(y.months)} months)`),
  ],
  ['Taken, net', (y) => shekels(y.net)],
  ['Taken, real', (y) => shekels(y.netReal)],
  ['Tax', (y) => shekels(y.tax)],
  ['Fees and commissions', (y) => shekels(y.costs)],
  ['Balance at its end', (y) => shekels(y.balance)],
];
const HOME_YEARS: PlannerColumn<WithdrawYear>[] = [
  ['Apartment, cash', (y) => shekels(y.homeCash)],
  ['Apartment at its end', (y) => shekels(y.home)],
];
const TARGET_YEARS: PlannerColumn<WithdrawYear>[] = [['Injected', (y) => shekels(y.injected)]];
const NEEDS_YEARS: PlannerColumn<WithdrawYear>[] = [['Needs paid', (y) => shekels(y.spent)]];

/**
 * A withdrawal plan: the headline its rule calls for (a fixed amount: how long it lasts; a
 * percent: the income), the plan at the two bounds of the tax, the chart and the years.
 */
export function PlannerWithdrawResults({
  result,
  rule,
  home,
  option,
}: {
  result: WithdrawResult;
  /** The rule the plan was run with. */
  rule: WithdrawSettings['rule'];
  /** It was run with an apartment. */
  home: boolean;
  /** "Option A" when the two options are shown side by side. */
  option?: string | undefined;
}) {
  const fixed = rule === 'fixed';
  const target = rule === 'target';
  // A rule that owes a month can fail: a fixed amount, a target's (TY1), guardrails' (TY2).
  const ends = fixed || target || rule === 'guardrails';
  const [real, setReal] = useState(true);
  const { summary: s, rows } = result;
  // Dated needs (TY3): their column once any was paid.
  const needs = rows.some((r) => r.spent > 0);
  const first = rows[1]?.net ?? 0;
  const lastNet = rows.at(-1)?.net ?? 0;
  const left: PlannerCard = [
    'Left at the end',
    shekels(s.balance),
    home
      ? `The account; in shekels of the first day: ${shekels(s.balance_real)}`
      : `In shekels of the first day: ${shekels(s.balance_real)}. Sold then, after the commission and the tax: ${shekels(s.liquidation)}`,
  ];
  const apartment: PlannerCard[] = home
    ? [
        [
          'The apartment',
          fate(s),
          s.home_sale === null
            ? `Its sale at the end would leave ${shekels(s.home_worth)}`
            : `${SALE[s.home_sale]}; ${shekels(s.invested)} went into the account in all`,
        ],
        [
          'Net worth at the end',
          shekels(s.liquidation),
          `What selling the account and the apartment then would leave, after their costs and taxes; in shekels of the first day: ${shekels(s.liquidation_real)}`,
        ],
      ]
    : [];
  const lasts: PlannerCard =
    s.depleted_month === null
      ? [
          'Lasts',
          `All ${span(result.months)}`,
          s.short_months === 0
            ? 'Every month was paid in full'
            : `${span(s.short_months)} not paid in full, the first on ${datesIn(s.first_short_on ?? '')}; the others were`,
        ]
      : target
        ? [
            'The plan fails',
            datesIn(s.depleted_on ?? ''),
            `Month ${String(s.depleted_month)} asked more than the cap, ended below the floor or was not paid in full: ${span(s.short_months)} failed in all`,
          ]
        : [
            'The money ends',
            datesIn(s.depleted_on ?? ''),
            `From month ${String(s.depleted_month)} no month is paid in full again: ${span(s.months_paid)} were`,
          ];
  const needed: PlannerCard[] = [];
  if (result.needed_return !== null) {
    const [value, caption] = whereReached(
      result.needed_return,
      percent,
      'Any',
      'A constant one a year, for the plan to last',
    );
    needed.push([
      'Return needed',
      value,
      'The lowest return in shekels, the same every year, with which the withdrawals last to the end: before the fees and the tax, all of it growth and no dividends',
      caption,
    ]);
  }
  const injected: PlannerCard[] = target
    ? [
        [
          'Injected',
          shekels(s.injected),
          `Money from outside in ${span(s.months_injecting)}, the largest month ${shekels(s.largest_injection)}; in shekels of the first day ${shekels(s.injected_real)}, ${shekels(s.injected_pv)} at the objective’s discount rate`,
        ],
        [
          'Net cash flow, real',
          shekels(s.flow_real),
          'Taken less injected, in shekels of the first day',
        ],
      ]
    : [];
  const totals: PlannerCard[] = [
    ['Taken, net', shekels(s.taken), `In shekels of the first day: ${shekels(s.taken_real)}`],
    ['Tax paid', shekels(s.tax), 'On the gains of the sales, as they were made'],
    ['Fees and commissions', shekels(s.fees + s.commissions)],
    ...(s.spent > 0
      ? ([
          [
            'Needs paid',
            shekels(s.spent),
            `The dated needs, before the month’s income; in shekels of the first day: ${shekels(s.spent_real)}`,
          ],
        ] satisfies PlannerCard[])
      : []),
  ];
  const o = result.objective;
  if (o.kind !== 'end_value') {
    totals.push([objectiveLabel(o.kind), objectiveValue(o.kind, o.value), 'The objective, real']);
  }
  const got = result.accumulated;
  const account: PlannerCard[] =
    got === null
      ? []
      : [
          [
            'The account',
            shekels(got.value),
            `What the Market tab’s plan held on the first day: ${String(got.deposits)} deposits from ${datesIn(got.first)}, ${shekels(got.deposited)} put in. Its cost is ${plainPercent(got.cost_share)} of its value`,
          ],
        ];
  const cards: PlannerCard[] = fixed
    ? [lasts, ...needed, left, ...account, ...apartment, ...totals]
    : [
        // A percent ends only when the fees take what is left: then that comes first.
        ...(ends || s.depleted_month !== null ? [lasts] : []),
        ...needed,
        ...injected,
        ['Income, first month', shekels(first), 'What is left of the sale after tax and costs'],
        [
          'Lowest month, real',
          shekels(s.lowest_net_real),
          'The smallest monthly income, in shekels of the first day',
        ],
        ['Income, last month', shekels(lastNet)],
        left,
        ...account,
        ...apartment,
        ...totals,
      ];
  const lasting = (b: WithdrawSummary) =>
    b.depleted_on === null ? 'All of it' : `Until ${datesIn(b.depleted_on)}`;
  const bounds: PlannerColumn<[string, WithdrawSummary]>[] = [
    ['Cost share', ([label]) => label],
    ...(ends
      ? ([
          ['Lasts', ([, b]) => lasting(b)],
          ['Left at the end', ([, b]) => shekels(b.balance)],
        ] satisfies PlannerColumn<[string, WithdrawSummary]>[])
      : ([
          ['Taken, net', ([, b]) => shekels(b.taken)],
          ['Lowest month, real', ([, b]) => shekels(b.lowest_net_real)],
        ] satisfies PlannerColumn<[string, WithdrawSummary]>[])),
    ['Tax paid', ([, b]) => shekels(b.tax)],
    ...(home
      ? ([['The apartment', ([, b]) => fate(b)]] satisfies PlannerColumn<
          [string, WithdrawSummary]
        >[])
      : []),
  ];
  return (
    <>
      <h2 className={styles.heading}>
        {option === undefined ? 'Withdrawals:' : `${option}: withdrawals`} {datesIn(result.start)}{' '}
        to {datesIn(result.end)}
      </h2>
      <PlannerStory
        tab="withdraw"
        sentence={withdrawStory(result, fixed)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      <h2 className={styles.heading}>Over time</h2>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={real}
          onChange={(event) => {
            setReal(event.target.checked);
          }}
        />
        In shekels of the first day
      </label>
      <PlannerWithdrawChart
        rows={rows}
        real={real}
        depleted={s.depleted_month}
        home={home}
        ends={target ? 'The plan fails' : 'The money ends'}
      />
      <PlannerCards cards={cards} />
      {result.floor !== null && result.ceiling !== null ? (
        <>
          <h2 className={styles.heading}>The tax, between its two bounds</h2>
          <PlannerTable
            label="Tax bounds"
            columns={bounds}
            rows={[
              ['0%: everything sold is gain', result.floor],
              [`${plainPercent(s.cost_share)}: as entered`, s],
              ['100%: only growth is gain', result.ceiling],
            ]}
          />
          <p className={styles.note}>
            The capital’s purchases are not known, so the cost share stands in for them. At 0% every
            sale is all gain: the least reaches the hand. At 100% all was bought on the first day,
            so only the growth since is taxed: the most.
            {target &&
              ' A target’s amount is net of the tax, so the bounds differ in what is sold, and so in the balance, the income and when the plan fails.'}
            {home &&
              ' With an apartment, the bounds may also differ in when it is sold; a percent that must sell more than its twelfth to pay costs has a balance that depends on the cost share too.'}
          </p>
        </>
      ) : (
        <p className={styles.note}>
          The tax is each lot’s own: the lots are the Market tab’s deposits, sold first in, first
          out within each asset, so there are no bounds. That order is the rule for identical
          securities (regulation 5 of the 2002 regulations); a model, not tax advice.
        </p>
      )}
      {result.reversed !== null && (
        <>
          <h2 className={styles.heading}>The order of the months</h2>
          <PlannerTable
            label="The months in reverse order"
            columns={[
              ['Order', ([label]) => label],
              ...(ends
                ? ([['Lasts', ([, b]) => lasting(b)]] satisfies PlannerColumn<
                    [string, WithdrawSummary]
                  >[])
                : ([
                    ['Lowest month, real', ([, b]) => shekels(b.lowest_net_real)],
                  ] satisfies PlannerColumn<[string, WithdrawSummary]>[])),
              ['Left at the end', ([, b]) => shekels(b.balance)],
              ['Taken, net', ([, b]) => shekels(b.taken)],
            ]}
            rows={[
              ['As it happened', s],
              ['In reverse', result.reversed],
            ]}
          />
          <p className={styles.note}>
            The market’s months, last first; the CPI{home ? ' and the apartment' : ''} as they were.{' '}
            {fixed
              ? 'A fixed amount sells more units after a fall, so bad years first cost more than the same years last: the order matters.'
              : target
                ? 'A target withdraws less after a fall and asks for injections below it, so the order changes both.'
                : home
                  ? 'A percent of the account alone ends with the same balance either way; the apartment’s sale or costs change what is sold, so here the two can differ.'
                  : 'A percent ends with the same balance either way; what it paid on the way differs.'}
          </p>
        </>
      )}
      <h2 className={styles.heading}>By year</h2>
      <PlannerTable
        label="Withdrawals by year"
        columns={[
          ...YEARS,
          ...(home ? HOME_YEARS : []),
          ...(target ? TARGET_YEARS : []),
          ...(needs ? NEEDS_YEARS : []),
        ]}
        rows={byYear(rows)}
        scroll
      />
      <PlannerHeading
        csv="withdrawals"
        rows={rows}
        fields={[
          'month',
          'date',
          'prices',
          'due',
          'sold',
          'commission',
          'tax',
          'fee',
          'net',
          'net_real',
          'balance',
          'balance_floor',
          'balance_ceiling',
          'net_floor',
          'net_ceiling',
          ...(home ? (['home', 'home_cash', 'invested'] as const) : []),
          ...(target ? (['injected'] as const) : []),
          ...(needs ? (['spent'] as const) : []),
        ]}
      >
        Every month, as a file
      </PlannerHeading>
      <p className={styles.note}>
        Each month on its date: the account fee, the sale and its tax. A loss is carried forward
        against later gains. The numbers are a model, not advice.
      </p>
    </>
  );
}
