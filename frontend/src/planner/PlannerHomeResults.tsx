import type { HomeResult } from '../api/planner.ts';
import type { Headline } from '../store/plannerBaselineStore.ts';
import { PlannerStory } from './PlannerStory.tsx';
import { homeStory } from './plannerSentence.ts';
import { datesIn, formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import styles from './Planner.module.css';
import { PlannerHeadline } from './PlannerHeadline.tsx';
import { PlannerHeading } from './PlannerHeading.tsx';
import { PlannerLinesChart } from './PlannerLinesChart.tsx';
import {
  percent,
  plainPercent,
  pointsSince,
  shekels,
  shekelsSince,
  signedShekels,
} from './plannerFormat.ts';
import { flow, level } from './plannerColumns.ts';
import { PlannerTable, type PlannerColumn } from './PlannerTable.tsx';

type TrackRow = HomeResult['tracks'][number];
type PathRow = HomeResult['path'][number];
type ScheduleRow = HomeResult['schedule'][number];

const TRACKS: PlannerColumn<TrackRow>[] = [
  ['Track', (_, index) => String(index + 1)],
  ['Amount', (t) => shekels(t.amount)],
  ['Months', (t) => String(t.months)],
  ['First rate', (t) => percent(t.first_rate)],
  ['First payment', (t) => shekels(t.first_payment)],
  ['Highest payment', (t) => shekels(t.highest_payment)],
  ['Interest, whole term', (t) => shekels(t.total_interest)],
  ['Linkage, whole term', (t) => shekels(t.total_linkage)],
];

const PATH: PlannerColumn<PathRow>[] = [
  ['Date', (p) => datesIn(p.date)],
  level('Value', (p) => p.value),
  level('Mortgage balance', (p) => p.balance),
  flow('Payment', (p) => p.payment),
  flow('Owner costs', (p) => p.costs),
  flow('Rent', (p) => p.rent),
  level('Net worth if sold', (p) => p.net_worth),
];

const SCHEDULE: PlannerColumn<ScheduleRow>[] = [
  ['Date', (r) => datesIn(r.date)],
  flow('Payment', (r) => r.payment),
  flow('Principal', (r) => r.principal),
  flow('Interest', (r) => r.interest),
  flow('Linkage', (r) => r.linkage),
  level('Balance', (r) => r.balance),
  ['Rate', (r) => percent(r.rate)],
];

const dayOf = (row: { date: string }) => row.date;

const YEAR_NOTE =
  'A year adds up its payments; a balance or a value is the year’s last. Open a year for its months.';

/** A rise of a yearly rate in whole points: `+1 point`, `+2 points`. */
const rise = (fraction: number) => {
  const points = Math.round(fraction * 100);
  return `${format(points, 'count', { signed: true })} point${points === 1 ? '' : 's'}`;
};

/** An apartment run: the totals, each track, and the months until the sale and of the loan. */
export function PlannerHomeResults({
  result,
  before,
}: {
  result: HomeResult;
  /** The headline of the run before this one (UI1). */
  before: Headline | null;
}) {
  const s = result.summary;
  // The stress rows are over the loan's whole term, so they are set against its highest payment.
  const highest = Math.max(0, ...result.schedule.map((row) => row.payment));
  const sold = result.path.at(-1)?.date;
  const along = (pick: (row: PathRow) => number) =>
    result.path.map((row) => ({ date: row.date, value: pick(row) }));
  return (
    <>
      <PlannerStory
        tab="home"
        sentence={homeStory(result)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      <PlannerHeadline
        tab="home"
        numbers={[
          [
            [
              sold === undefined
                ? 'Net worth at the sale'
                : `Net worth at the sale on ${formatDay(sold)}`,
              shekels(s.net_worth),
              'The value less the costs, the balance and the tax',
            ],
            s.net_worth,
            shekelsSince,
          ],
          [
            [
              'Yearly return',
              percent(s.xirr),
              'XIRR on the cash put in: the equity, the costs and the payments, against the rent and the net worth',
            ],
            s.xirr,
            pointsSince,
          ],
          [
            ['Net worth, real', shekels(s.net_worth_real), 'In shekels of the purchase day'],
            s.net_worth_real,
            shekelsSince,
          ],
          [
            ['Yearly return, real', percent(s.xirr_real), 'After inflation'],
            s.xirr_real,
            pointsSince,
          ],
        ]}
        before={before}
        groups={[
          [
            'Purchase',
            [
              ['Loan', shekels(s.loan), `With ${shekels(s.equity)} of equity`],
              ['Purchase tax', shekels(s.purchase_tax)],
              [
                'Purchase costs',
                shekels(s.purchase_costs),
                'The tax, the lawyer, the broker, the renovation',
              ],
            ],
          ],
          [
            'Until the sale',
            [
              ['First payment', shekels(s.first_payment)],
              ['Highest payment', shekels(s.highest_payment), 'Until the sale'],
              [
                'Paid to the bank',
                shekels(s.paid),
                `Until the sale. Interest charged: ${shekels(s.interest)}; linkage added to the balance: ${shekels(s.linkage)}`,
              ],
              ['Owner costs', shekels(s.owner_costs), 'Maintenance and insurance until the sale'],
              ['Rent', shekels(s.rent), 'Saved or received until the sale'],
            ],
          ],
          [
            'The sale',
            [
              ['Value at the sale', shekels(s.value)],
              ['Mortgage balance at the sale', shekels(s.balance)],
              [
                'Selling costs',
                shekels(s.selling_costs + s.early_repayment_fee),
                `Of it ${shekels(s.early_repayment_fee)} for repaying the mortgage early`,
              ],
              ['Betterment tax', shekels(s.betterment_tax)],
            ],
          ],
        ]}
      />
      <PlannerLinesChart
        title="The apartment along the plan"
        lines={[
          { name: 'Value', path: along((p) => p.value) },
          { name: 'Mortgage balance', path: along((p) => p.balance) },
          { name: 'Net worth if sold', path: along((p) => p.net_worth) },
        ]}
        note="Net worth if sold on that day: the value less the selling costs, the balance and the tax."
      />
      {s.loan > 0 && (
        <PlannerLinesChart
          title="Loan to value"
          lines={[{ name: 'Loan to value', path: along((p) => p.balance / p.value) }]}
          show={plainPercent}
          note="The mortgage balance over the apartment’s value on that day: it falls as the loan is paid and as the value grows, and rises when the value falls or linkage adds to the balance."
        />
      )}
      {result.tracks.length > 0 && (
        <>
          <h2 className={styles.heading}>Mortgage tracks</h2>
          <PlannerTable label="Mortgage tracks" columns={TRACKS} rows={result.tracks} />
        </>
      )}
      {result.tracks.length > 0 && (
        <>
          <h2 className={styles.heading}>If the Bank of Israel rate rose</h2>
          {result.stress.length > 0 ? (
            <>
              <PlannerTable
                label="Rate stress"
                columns={[
                  ['Bank of Israel rate', (row) => rise(row.rise)],
                  ['Highest payment, whole term', (row) => shekels(row.highest_payment)],
                  ['Against the plan', (row) => signedShekels(row.highest_payment - highest)],
                  ['Paid until the sale', (row) => shekels(row.paid)],
                ]}
                rows={result.stress}
              />
              <p className={styles.note}>
                The same loan with the Bank of Israel rate that much higher from the second month
                on, all else as entered: a prime track pays more at once, a variable one from its
                next reset. The highest payment spans the whole loan, past the sale.
              </p>
            </>
          ) : (
            <p className={styles.note}>
              No payment would change: a fixed track does not follow the Bank of Israel rate, and a
              variable one only at a reset inside its term.
            </p>
          )}
        </>
      )}
      <PlannerHeading
        csv="apartment path"
        rows={result.path}
        fields={['date', 'value', 'balance', 'payment', 'costs', 'rent', 'net_worth']}
      >
        Until the sale ({s.months} months)
      </PlannerHeading>
      <PlannerTable
        label="Until the sale"
        columns={PATH}
        rows={result.path}
        scroll
        dayOf={dayOf}
        yearNote={YEAR_NOTE}
      />
      {result.schedule.length > 0 && (
        <>
          <PlannerHeading
            csv="mortgage schedule"
            rows={result.schedule}
            fields={['date', 'payment', 'principal', 'interest', 'linkage', 'balance', 'rate']}
          >
            Mortgage schedule, the whole term ({result.schedule.length} months)
          </PlannerHeading>
          <PlannerTable
            label="Mortgage schedule"
            columns={SCHEDULE}
            rows={result.schedule}
            scroll
            dayOf={dayOf}
            yearNote={YEAR_NOTE}
          />
        </>
      )}
    </>
  );
}
