import { useState } from 'react';

import type { MortgageOption, MortgageResult, MortgageSale } from '../../api/mortgage.ts';
import { Button } from '../../components/Button.tsx';
import { formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import { money, unitPrice, unitsText } from '../../portfolio/ledgerView.ts';
import type { MortgageForm } from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { PlannerConstantChart } from '../PlannerConstantChart.tsx';
import { shekels, signedShekels } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerStory } from '../PlannerStory.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import { MortgageHistory } from './MortgageHistory.tsx';
import { MortgageTracks } from './MortgageTracks.tsx';
import { mortgageStory, WAYS } from './mortgageWords.ts';

const INVEST = 'Invest';
const pct = (value: number | null | undefined) => format(value, 'percent');
const count = (value: number) => format(value, 'count');

/** A measure's name, then its value by way. */
type Line = readonly [name: string, ...values: string[]];
const lines = (ways: readonly string[]): PlannerColumn<Line>[] =>
  ['', ...ways].map((way, i) => [way, (line) => line[i]]);
const BOTH = [WAYS.shorter, WAYS.lower];

const FIELDS = [
  'way',
  'fee',
  'next_payment',
  'payments_left',
  'ends',
  'paid_from_now_on',
  'left_at_the_end',
  'left_at_the_end_real',
  'investing_ahead',
  'return_needed_pct',
] as const;
const waysFile = ({ keep, options }: MortgageResult) =>
  [{ way: INVEST, ...keep, fee: { total: null }, ahead: null, bar: null }, ...options].map((o) => ({
    way: 'after' in o ? WAYS[o.after] : o.way,
    fee: o.fee.total,
    next_payment: o.payment,
    payments_left: o.payments,
    ends: o.ends,
    paid_from_now_on: o.to_pay,
    left_at_the_end: o.money,
    left_at_the_end_real: o.money_real,
    investing_ahead: o.ahead,
    return_needed_pct: o.bar?.nominal_pct ?? null,
  }));

/** What a run answers: the three ways, the return that decides, the fee and a holding's sale. */
export function MortgageResults({
  result,
  form,
  running,
  onDraw,
}: {
  result: MortgageResult;
  /** The one it ran with. */
  form: MortgageForm;
  running: 'run' | 'draw' | null;
  onDraw: () => void;
}) {
  const { keep, options, average, granted } = result;
  const [against, setAgainst] = useState<MortgageOption['after']>('shorter');
  const beside = options.find((o) => o.after === against) ?? options[0];
  const by = (name: string, cell: (o: MortgageOption) => string): Line => [
    name,
    ...options.map(cell),
  ];
  const all = (name: string, kept: string, cell: (o: MortgageOption) => string): Line => [
    name,
    kept,
    ...options.map(cell),
  ];
  const drawn = (name: string, i: number) => by(name, (o) => pct(o.drawn?.[i]));
  return (
    <>
      <PlannerStory
        tab="mortgage"
        sentence={mortgageStory(result, form.yearly)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      <PlannerHeading csv="mortgage ways" rows={waysFile(result)} fields={FIELDS}>
        The three ways
      </PlannerHeading>
      <PlannerTable
        label="The three ways"
        columns={lines([INVEST, ...BOTH])}
        rows={[
          all('The bank’s fee', shekels(0), (o) => shekels(o.fee.total)),
          all('The next payment, all the loan', shekels(keep.payment), (o) => shekels(o.payment)),
          all('Payments left of the track', count(keep.payments), (o) => count(o.payments)),
          all('Its last payment', formatDay(keep.ends), (o) => formatDay(o.ends)),
          all('Paid to the bank from now on', shekels(keep.to_pay), (o) => shekels(o.to_pay)),
          all('In the account at the end, after tax', shekels(keep.money), (o) => shekels(o.money)),
          all(`The same in the money of ${formatDay(result.day)}`, shekels(keep.money_real), (o) =>
            shekels(o.money_real),
          ),
          all('What investing leaves above it', '—', (o) => signedShekels(o.ahead)),
        ]}
      />
      <p className={styles.note}>
        {shekels(result.amount)} repaid of {shekels(result.left)} left of the track, and of{' '}
        {shekels(result.owed)} left of the loan. The end is {formatDay(keep.ends)}, when the track
        would have ended: until then every way takes the same money out of the household, and what a
        repayment saves is invested as it is saved.
      </p>
      <h2 className={styles.heading}>The return that decides</h2>
      <div className={styles.grid}>
        <PlannerSelect
          label="Investing against"
          value={against}
          options={options.map((o) => [o.after, WAYS[o.after]] as const)}
          onChange={setAgainst}
        />
      </div>
      {beside !== undefined && (
        <PlannerConstantChart
          result={{
            // The chart's rates are fractions.
            curve: beside.curve.map((p) => ({ ...p, value: p.value / 100 })),
            difference: beside.ahead,
            solutions: beside.bar === null ? [] : [beside.bar.nominal_pct / 100],
          }}
          axis={{ id: 'market', label: 'Yearly return', unit: 'rate', value: form.yearly / 100 }}
          names={[INVEST, WAYS[beside.after]]}
        />
      )}
      <PlannerTable
        label="The return that decides"
        columns={lines(BOTH)}
        rows={[
          by('A year, after the account’s fees', (o) => pct(o.bar?.nominal_pct)),
          by('The same above the rise of prices', (o) => pct(o.bar?.real_pct)),
          by('With no tax at all', (o) => pct(o.bar?.untaxed_pct)),
          ...(result.worlds === null
            ? []
            : [
                drawn('Drawn worlds: a tenth are below', 0),
                drawn('Drawn worlds: half are below', 1),
                drawn('Drawn worlds: a tenth are above', 2),
              ]),
        ]}
      />
      <p className={styles.note}>
        Repaying earns the loan’s rate for certain, whatever that rate turns out to be; no
        investment’s return is certain.{' '}
        {result.worlds !== null &&
          `${count(result.worlds)} worlds of the Bank of Israel rate and the CPI, drawn from their history since 1994, which had rates above 10%.`}
      </p>
      <Button onClick={onDraw} disabled={running !== null}>
        {running === 'draw' ? 'Drawing…' : 'Draw worlds of the rate and the CPI'}
      </Button>
      <MortgageTracks result={result} form={form} after={against} />
      <h2 className={styles.heading}>The bank’s fee</h2>
      <PlannerTable
        label="The bank’s fee"
        columns={lines(BOTH)}
        rows={[
          by('Operational', (o) => shekels(o.fee.operational)),
          by('Without ten days’ notice', (o) => shekels(o.fee.no_notice)),
          by('The CPI’s average rise', (o) => shekels(o.fee.index)),
          by('Discounting', (o) => shekels(o.fee.discounting)),
          by('Reduction for the time since the grant', (o) => shekels(-o.fee.reduction)),
          by('In all, never below 0', (o) => shekels(o.fee.total)),
          by('By the bank’s other way', (o) => (o.fee.other === null ? '—' : shekels(o.fee.other))),
        ]}
      />
      <p className={styles.note}>
        {average === null
          ? 'Nothing is discounted: the track’s rate is not fixed ahead, or changes on this day.'
          : `The discounting is of ${count(result.discounted)} payments, by an average rate of new mortgages of ${pct(average.pct)} a year (${average.month ?? 'typed'})` +
            (granted === null
              ? '.'
              : ` and ${pct(granted.pct)} when it was granted (${granted.month ?? 'typed'}).`)}{' '}
        An estimate, not financial advice: the bank’s own statement decides.
      </p>
      {result.sales !== undefined && result.currency !== undefined && (
        <>
          <h2 className={styles.heading}>What is sold of {result.symbol}</h2>
          <PlannerTable
            label="What is sold"
            columns={lines(BOTH)}
            rows={(
              [
                ['Units', (s) => unitsText(s.units)],
                ['Sold for', (s) => money(s.gross, 'ILS')],
                ['The sale’s fee', (s) => money(s.fee, 'ILS')],
                ['This year’s tax on it', (s) => money(s.tax, 'ILS')],
                ['What stays', (s) => money(s.net, 'ILS')],
              ] as const satisfies readonly (readonly [string, (s: MortgageSale) => string])[]
            ).map(([name, cell]): Line => [name, ...(result.sales ?? []).map(cell)])}
          />
          <p className={styles.note}>
            Of {unitsText(result.held ?? 0)} held, at {unitPrice(result.price, result.currency)}
            {result.exempt === true && ', in an account that pays no tax on gains'}. Computed only:
            nothing is sold.
          </p>
        </>
      )}
      <MortgageHistory form={form} />
    </>
  );
}
