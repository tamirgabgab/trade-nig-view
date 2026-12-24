import type { EquityLot, EquityPlan, EquityRule, EquityYear } from '../api/planner.ts';
import { PlannerStory } from './PlannerStory.tsx';
import { equityStory } from './plannerSentence.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { Notice } from '../components/Notice.tsx';
import { type EquitySale, SALE_NAMES } from '../store/equityStore.ts';
import { type PlannerCard, PlannerCards } from './PlannerCards.tsx';
import { PlannerHeading } from './PlannerHeading.tsx';
import { PlannerTable } from './PlannerTable.tsx';
import { PlannerWorthChart } from './PlannerWorthChart.tsx';
import { cardShekels, percent, shekels } from './plannerFormat.ts';

/** A bar's time (UTC seconds) as 'YYYY-MM-DD'. */
const iso = (time: number) => new Date(time * 1000).toISOString().slice(0, 10);
const day = (time: number) => formatDay(iso(time));

const LOT_FIELDS = [
  'kind',
  'symbol',
  'currency',
  'bought',
  'start',
  'shares',
  'price_paid',
  'reference',
  'capital_from',
  'sold',
  'sale',
  'sale_price',
  'rate',
  'spent',
  'proceeds',
  'work',
  'capital',
  'income',
  'surtax',
  'insurance',
  'capital_tax',
  'tax',
  'net',
  'index_net',
] as const;
const YEAR_FIELDS = [
  'year',
  'salary',
  'contributed',
  'refunded',
  'proceeds',
  'work',
  'capital',
  'losses',
  'income',
  'surtax',
  'insurance',
  'capital_tax',
  'tax',
  'cash',
] as const satisfies readonly (keyof EquityYear)[];

/** A lot's price in its stock's currency: the market's, which Hide amounts leaves (QW5). */
const stock = (lot: EquityLot, value: number) =>
  format(value, 'money', { currency: lot.currency === 'ILS' ? '₪' : '$', yours: false });

const BOUGHT: Record<string, string> = { ESPP: 'Bought', RSU: 'Vested' };
/** The columns a plan alone has no use for (an RSU pays nothing). */
const DROP: Record<string, readonly string[]> = {
  ESPP: ['Plan', 'Granted'],
  RSU: ['Plan', 'Price paid', 'Paid ₪', 'Contributed', 'Refunded'],
};

/**
 * A plan view's result (`name`: ESPP, RSU or Together): the summary, every sale rule side by
 * side, the value, the lots, the years.
 */
export function PlannerEquityResults({ plan, name }: { plan: EquityPlan; name: string }) {
  const saleName = (rule: EquitySale) =>
    rule === 'hold'
      ? plan.hold_years === null
        ? 'After each plan’s years'
        : `After ${format(plan.hold_years, 'count')} years`
      : rule === 'quick' && name !== 'ESPP'
        ? name === 'RSU'
          ? 'On the vest day'
          : 'On the purchase or vest day'
        : (SALE_NAMES.find(([s]) => s === rule)?.[1] ?? rule);
  const s = plan.summary;
  const drop = DROP[name] ?? [];
  const lots = (
    [
      ['Plan', (lot) => lot.kind.toUpperCase()],
      [BOUGHT[name] ?? 'Bought or vested', (lot) => day(lot.bought)],
      ['Granted', (lot) => (lot.kind === 'rsu' ? day(lot.start) : '')],
      [
        'Shares',
        (lot) =>
          format(lot.shares, Number.isInteger(lot.shares) ? 'count' : 'quantity', { yours: true }),
      ],
      ['Price paid', (lot) => stock(lot, lot.price_paid)],
      ['102 value', (lot) => stock(lot, lot.reference)],
      ['24 months end', (lot) => day(lot.capital_from)],
      ['Sold', (lot) => (lot.sold ? day(lot.sale) : 'Unsold')],
      ['Sale close', (lot) => stock(lot, lot.sale_price)],
      [
        'Sale rate ₪/$',
        (lot) => (lot.sold && lot.currency !== 'ILS' ? format(lot.rate, 'fx') : ''),
      ],
      ['Paid ₪', (lot) => shekels(lot.spent)],
      ['Proceeds ₪', (lot) => shekels(lot.proceeds)],
      ['Work income ₪', (lot) => shekels(lot.work)],
      ['Capital gain ₪', (lot) => shekels(lot.capital)],
      ['Tax ₪', (lot) => shekels(lot.tax)],
      ['Net ₪', (lot) => shekels(lot.net)],
      [`In ${plan.index_symbol} ₪`, (lot) => shekels(lot.index_net)],
    ] satisfies [string, (lot: EquityLot) => string][]
  ).filter(([header]) => !drop.includes(header));
  const years = (
    [
      ['Year', (row) => String(row.year)],
      ['Contributed', (row) => shekels(row.contributed)],
      ['Refunded', (row) => shekels(row.refunded)],
      ['Proceeds', (row) => shekels(row.proceeds)],
      ['Work income', (row) => shekels(row.work)],
      ['Capital gains', (row) => shekels(row.capital)],
      ['Capital losses', (row) => shekels(row.losses)],
      ['Income tax', (row) => shekels(row.income)],
      ['Surtax', (row) => shekels(row.surtax)],
      ['National Insurance and health', (row) => shekels(row.insurance)],
      ['Capital gains tax', (row) => shekels(row.capital_tax)],
      ['Tax', (row) => shekels(row.tax)],
      ['Cash flow', (row) => shekels(row.cash)],
    ] satisfies [string, (row: EquityYear) => string][]
  ).filter(([header]) => !drop.includes(header));
  const rules: [string, (rule: EquityRule) => string][] = [
    ['Sell each lot', (rule) => saleName(rule.sale) + (rule.chosen ? ' (chosen)' : '')],
    ['Net', (rule) => shekels(rule.net)],
    ['Gain', (rule) => shekels(rule.gain)],
    ['Tax', (rule) => shekels(rule.tax)],
    ['Tax of the gain', (rule) => percent(rule.effective_rate)],
  ];
  const path = (values: number[]) =>
    plan.curve.time.map((t, i) => ({ date: iso(t), worth: values[i] ?? 0 }));
  const unsold = plan.lots.some((lot) => !lot.sold);
  // The file's dates as ISO days and "sold" as a word (csv.ts takes numbers and text).
  const csvLots = plan.lots.map((lot) => ({
    ...lot,
    bought: iso(lot.bought),
    start: iso(lot.start),
    capital_from: iso(lot.capital_from),
    sale: iso(lot.sale),
    sold: lot.sold ? 'yes' : 'no',
  }));
  // The cards' totals in the home currency at the plan's last rate (DEF5).
  const card = (value: number) => cardShekels(value, plan.usd_ils_last);
  return (
    <>
      <PlannerStory
        tab="equity"
        sentence={equityStory(plan, name)}
        warnings={plan.warnings}
        assumptions={plan.assumptions}
      />
      <PlannerWorthChart
        paths={{ x: path(plan.curve.plan), y: path(plan.curve.index) }}
        names={[name, plan.index_symbol]}
      />
      <PlannerCards
        cards={[
          ...(name === 'RSU'
            ? []
            : ([
                ['Contributed', card(s.contributed), 'From the salary, every month'],
                ['Refunded', card(s.refunded), 'The limit’s excess and what was left over'],
              ] satisfies PlannerCard[])),
          ['Net', card(s.net), 'Every lot after its tax, unsold ones as if sold today'],
          ...(name === 'RSU'
            ? []
            : [['Gain', card(s.gain), 'The net less the contributions'] satisfies PlannerCard]),
          ['Tax', card(s.tax)],
          ...(s.apart_tax === null
            ? []
            : [
                [
                  'Tax, each plan alone',
                  card(s.apart_tax),
                  'Together a year’s work income from both plans shares its brackets',
                ] satisfies PlannerCard,
              ]),
          ['Tax of the gain', percent(s.effective_rate)],
          ...(unsold
            ? [['Unsold, after tax', card(s.unsold_value - s.unsold_tax)] satisfies PlannerCard]
            : []),
          ...(s.unvested > 0
            ? [
                [
                  'Unvested shares',
                  format(s.unvested, 'quantity'),
                  'Granted, vesting after the last bar: not in the totals',
                ] satisfies PlannerCard,
              ]
            : []),
          [
            `The same in ${plan.index_symbol}`,
            shekels(s.index_net),
            name === 'ESPP'
              ? `Each lot’s shekels in ${plan.index_symbol} on its day, sold the same day, 25% on the gain`
              : `Each lot’s shekels (an RSU lot’s net if sold at the vest) in ${plan.index_symbol} on its day, sold the same day, 25% on the gain`,
          ],
        ]}
      />
      {!plan.verified && (
        <Notice>
          Not verified: the tax rules (section 102, 3(i), the surtax, National Insurance) are copied
          from their sources, unchecked (ES7).
        </Notice>
      )}
      <PlannerTable label="Sale rules compared" columns={rules} rows={plan.rules} />
      <PlannerHeading csv={`${name} lots`} rows={csvLots} fields={LOT_FIELDS}>
        Lots
      </PlannerHeading>
      <PlannerTable label={`${name} lots`} columns={lots} rows={plan.lots} scroll />
      <PlannerHeading csv={`${name} years`} rows={plan.years} fields={YEAR_FIELDS}>
        Years
      </PlannerHeading>
      <PlannerTable label={`${name} years`} columns={years} rows={plan.years} scroll />
    </>
  );
}
