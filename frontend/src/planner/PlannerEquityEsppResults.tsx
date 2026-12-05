import type { EquityLot, EquityPlan, EquityRule, EquityYear } from '../api/planner.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { Notice } from '../components/Notice.tsx';
import { type EquitySale, SALE_NAMES } from '../store/equityStore.ts';
import styles from './Planner.module.css';
import { type PlannerCard, PlannerCards } from './PlannerCards.tsx';
import { PlannerHeading } from './PlannerHeading.tsx';
import { PlannerTable } from './PlannerTable.tsx';
import { PlannerWorthChart } from './PlannerWorthChart.tsx';
import { percent, shekels } from './plannerFormat.ts';

/** A bar's time (UTC seconds) as 'YYYY-MM-DD'. */
const iso = (time: number) => new Date(time * 1000).toISOString().slice(0, 10);
const day = (time: number) => formatDay(iso(time));

const LOT_FIELDS = [
  'bought',
  'offering_start',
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

/** The plan's result: the summary, every sale rule side by side, the value, the lots, the years. */
export function PlannerEquityEsppResults({ plan, sale }: { plan: EquityPlan; sale: EquitySale }) {
  const saleName = (rule: EquitySale) =>
    rule === 'hold'
      ? `After ${format(plan.hold_years, 'count')} years`
      : (SALE_NAMES.find(([s]) => s === rule)?.[1] ?? rule);
  const s = plan.summary;
  const stock = (value: number) =>
    format(value, 'money', { currency: s.currency === 'ILS' ? '₪' : '$' });
  const lots: [string, (lot: EquityLot) => string][] = [
    ['Bought', (lot) => day(lot.bought)],
    ['Shares', (lot) => format(lot.shares, Number.isInteger(lot.shares) ? 'count' : 'quantity')],
    ['Price paid', (lot) => stock(lot.price_paid)],
    ['Close on the day', (lot) => stock(lot.reference)],
    ['24 months end', (lot) => day(lot.capital_from)],
    ['Sold', (lot) => (lot.sold ? day(lot.sale) : 'Unsold')],
    ['Sale close', (lot) => stock(lot.sale_price)],
    ['Paid ₪', (lot) => shekels(lot.spent)],
    ['Proceeds ₪', (lot) => shekels(lot.proceeds)],
    ['Work income ₪', (lot) => shekels(lot.work)],
    ['Capital gain ₪', (lot) => shekels(lot.capital)],
    ['Tax ₪', (lot) => shekels(lot.tax)],
    ['Net ₪', (lot) => shekels(lot.net)],
    [`In ${plan.index_symbol} ₪`, (lot) => shekels(lot.index_net)],
  ];
  const years: [string, (row: EquityYear) => string][] = [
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
  ];
  const rules: [string, (rule: EquityRule) => string][] = [
    ['Sell each lot', (rule) => saleName(rule.sale) + (rule.sale === sale ? ' (chosen)' : '')],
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
    offering_start: iso(lot.offering_start),
    capital_from: iso(lot.capital_from),
    sale: iso(lot.sale),
    sold: lot.sold ? 'yes' : 'no',
  }));
  return (
    <>
      <PlannerCards
        cards={[
          ['Contributed', shekels(s.contributed), 'From the salary, every month'],
          ['Refunded', shekels(s.refunded), 'The limit’s excess and what was left over'],
          ['Net', shekels(s.net), 'Every lot after its tax, unsold ones as if sold today'],
          ['Gain', shekels(s.gain), 'The net less the contributions'],
          ['Tax', shekels(s.tax)],
          ['Tax of the gain', percent(s.effective_rate)],
          ...(unsold
            ? [['Unsold, after tax', shekels(s.unsold_value - s.unsold_tax)] as PlannerCard]
            : []),
          [
            `The same in ${plan.index_symbol}`,
            shekels(s.index_net),
            `Each lot’s shekels in ${plan.index_symbol} on its day, sold the same day, 25% on the gain`,
          ],
        ]}
      />
      {!plan.verified && (
        <Notice>
          Not verified: the tax rules (section 102, 3(i), the surtax, National Insurance) are copied
          from their sources, unchecked (ES7).
        </Notice>
      )}
      {plan.warnings.map((warning) => (
        <p key={warning} className={styles.note}>
          {warning.endsWith('.') ? warning : `${warning}.`}
        </p>
      ))}
      <PlannerTable label="Sale rules compared" columns={rules} rows={plan.rules} />
      <PlannerWorthChart
        paths={{ x: path(plan.curve.plan), y: path(plan.curve.index) }}
        names={['ESPP', plan.index_symbol]}
      />
      <PlannerHeading csv="ESPP lots" rows={csvLots} fields={LOT_FIELDS}>
        Lots
      </PlannerHeading>
      <PlannerTable label="ESPP lots" columns={lots} rows={plan.lots} scroll />
      <PlannerHeading csv="ESPP years" rows={plan.years} fields={YEAR_FIELDS}>
        Years
      </PlannerHeading>
      <PlannerTable label="ESPP years" columns={years} rows={plan.years} scroll />
    </>
  );
}
