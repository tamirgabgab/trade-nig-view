import { useState } from 'react';

import type { RefinancedTrack, RefinanceResult } from '../../api/mortgage.ts';
import { formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import type { MortgageForm } from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { PlannerConstantChart } from '../PlannerConstantChart.tsx';
import { shekels, signedShekels, span } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerStory } from '../PlannerStory.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import { MortgageRefinanceHistory } from './MortgageRefinanceHistory.tsx';
import { trackName } from './mortgageWords.ts';
import { ratesOf, refinanceStory } from './refinanceWords.ts';

const pct = (value: number | null | undefined) => format(value, 'percent');
const total = (rows: readonly RefinancedTrack[], cell: (t: RefinancedTrack) => number) =>
  rows.reduce((sum, t) => sum + cell(t), 0);

/** A measure's name, then its value by column. */
type Line = readonly [name: string, ...values: string[]];
const lines = (heads: readonly string[]): PlannerColumn<Line>[] =>
  ['', ...heads].map((head, i) => [head, (line) => line[i]]);

const FIELDS = [
  'track',
  'left',
  'rate_now_pct',
  'offer_pct',
  'pays_below_pct',
  'fee',
  'other_costs',
  'next_payment_now',
  'next_payment_after',
  'ends',
  'gain',
] as const;
const tracksFile = ({ tracks }: RefinanceResult) =>
  tracks.map((t) => ({
    track: t.track + 1,
    left: t.left,
    rate_now_pct: t.rate_pct,
    offer_pct: t.offer_pct,
    pays_below_pct: t.pays_below_pct,
    fee: t.fee.total,
    other_costs: t.costs,
    next_payment_now: t.payment[0],
    next_payment_after: t.payment[1],
    ends: t.ends,
    gain: t.gain,
  }));

/** What a refinancing answers: the whole loan as it is and after it, each track, the rate that
 *  decides, what waiting is worth, the fees, and the same in every month there are rates for. */
export function MortgageRefinanced({
  result,
  form,
}: {
  result: RefinanceResult;
  /** The one it ran with. */
  form: MortgageForm;
}) {
  const { day, tracks, payment, to_pay: toPay, back_months: back, waits } = result;
  const [picked, setPicked] = useState(0);
  const track = tracks.find((t) => t.track === picked) ?? tracks[0];
  const short = (t: RefinancedTrack) => `Track ${String(t.track + 1)}`;
  /** A line of the tracks and, when there are a few, all of them. */
  const by = (
    name: string,
    cell: (t: RefinancedTrack) => number,
    show: (value: number) => string = shekels,
  ): Line => [
    name,
    ...tracks.map((t) => show(cell(t))),
    ...(tracks.length > 1 ? [show(total(tracks, cell))] : []),
  ];
  const heads = [...tracks.map(short), ...(tracks.length > 1 ? ['All'] : [])];
  const rates = track && ratesOf(track, form);
  const averaged = tracks.filter((t) => t.average !== null);
  return (
    <>
      <PlannerStory
        tab="mortgage"
        sentence={refinanceStory(result)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      {result.costs === 0 && (
        <p className={styles.note}>
          Other costs are ₪0 here. An appraiser, the opening of the file and the registration of the
          new mortgage may be paid too: type what they add up to.
        </p>
      )}
      <h2 className={styles.heading}>The whole loan</h2>
      <PlannerTable
        label="The whole loan"
        columns={lines(['As it is', 'Refinanced'])}
        rows={[
          ['The next payment', shekels(payment[0]), shekels(payment[1])],
          ['Paid from now on, with the fees and costs', shekels(toPay[0]), shekels(toPay[1])],
          ['Paid on the day', shekels(0), shekels(result.cash)],
          [
            'That is back after',
            '—',
            result.cash === 0 ? '—' : back === null ? 'Never' : span(back),
          ],
          [`Gained, in the value of ${formatDay(day)}`, '—', signedShekels(result.gain)],
        ]}
      />
      <p className={styles.note}>
        Of {shekels(result.owed)} left of the loan, {shekels(total(tracks, (t) => t.left))} are
        refinanced. The gain is all the payments saved, each less the later it is; the sums paid are
        plain, so a longer loan pays more and may still gain.
      </p>
      <PlannerHeading csv="refinanced tracks" rows={tracksFile(result)} fields={FIELDS}>
        Track by track
      </PlannerHeading>
      <PlannerTable
        label="Track by track"
        columns={[
          ['Track', (t) => <span className={styles.wraps}>{trackName(form.tracks, t.track)}</span>],
          ['Rate now', (t) => ratesOf(t, form).now],
          ['New rate', (t) => ratesOf(t, form).offer],
          ['Pays below', (t) => ratesOf(t, form).decides],
          ['The bank’s fee', (t) => shekels(t.fee.total)],
          ['Last payment', (t) => formatDay(t.ends)],
          ['Gained', (t) => signedShekels(t.gain)],
        ]}
        rows={tracks}
      />
      <h2 className={styles.heading}>Where the gain comes from</h2>
      <PlannerTable
        label="Where the gain comes from"
        columns={lines(heads)}
        rows={[
          by('The old payments’ worth, above the debt', (t) => t.above, signedShekels),
          by('The new loan, above its payments’ worth', (t) => t.below, signedShekels),
          by('The bank’s fee', (t) => -t.fee.total, signedShekels),
          by('Other costs, by what is left', (t) => -t.costs, signedShekels),
          by('Gained', (t) => t.gain, signedShekels),
        ]}
      />
      <p className={styles.note}>
        Payments are worth, on the day, what they are at the average rate of new mortgages:{' '}
        {tracks
          .map((t) => `${pct(t.discount_pct)} a year for ${short(t).toLowerCase()}`)
          .join(', ')}
        . The bank’s fee takes the first line of a fixed track, but for the reduction, now{' '}
        {pct(result.reduction_pct)}: a fall of the average rate alone gains no more than that,
        unless the loan was above the average when it was granted. An offer below the average is
        what gains in the second line; for prime, a variable rate, another kind or another length,
        that line is not ₪0 at the average either.
      </p>
      <h2 className={styles.heading}>The rate that decides</h2>
      {tracks.length > 1 && (
        <div className={styles.grid}>
          <PlannerSelect
            label="The new rate of"
            className={styles.wide}
            value={String(track?.track)}
            options={tracks.map((t) => [String(t.track), trackName(form.tracks, t.track)] as const)}
            onChange={(value) => {
              setPicked(Number(value));
            }}
          />
        </div>
      )}
      {track !== undefined && rates !== undefined && (
        <>
          <PlannerConstantChart
            result={{
              // The chart's rates are fractions.
              curve: track.curve.map((p) => ({ ...p, value: p.value / 100 })),
              difference: track.gain,
              solutions: track.pays_below_pct === null ? [] : [track.pays_below_pct / 100],
            }}
            axis={{
              id: 'market',
              label: rates.prime ? 'New spread on prime' : 'New rate',
              unit: 'rate',
              value: track.offer_pct / 100,
            }}
            names={['Refinancing', 'Staying']}
          />
          <p className={styles.note}>
            {track.pays_below_pct === null
              ? 'No rate makes up for what is paid.'
              : `Refinancing gains below ${rates.decides}, and the offer is ${rates.offer}.`}{' '}
            {track.average_offer_pct !== null &&
              `Today’s average of such loans is ${
                rates.prime
                  ? `prime ${format(track.average_offer_pct, 'percent', { signed: true })}`
                  : pct(track.average_offer_pct)
              } (${track.average_offer_month ?? ''}).`}
          </p>
        </>
      )}
      <h2 className={styles.heading}>Now, or later</h2>
      {waits.length === 0 ? (
        <p className={styles.note}>
          No later day has a lower fee for these tracks: nothing is discounted on them, or every
          reduction is already there.
        </p>
      ) : (
        <>
          <PlannerTable
            label="Now, or later"
            columns={[
              ['Refinanced on', (w) => formatDay(w.day)],
              ['Off the discounting', (w) => pct(w.reduction_pct)],
              [
                'A rate changes',
                (w) => w.changes.map((i) => `Track ${String(i + 1)}`).join(', ') || '—',
              ],
              ['The bank’s fee', (w) => shekels(w.fee)],
              [`Gained, value of ${formatDay(day)}`, (w) => signedShekels(w.gain)],
              [
                'The offers may rise by',
                (w) =>
                  w.rise_pct === null
                    ? '—'
                    : `${format(w.rise_pct, 'number', { signed: true })} points`,
              ],
            ]}
            rows={[
              {
                day,
                reduction_pct: result.reduction_pct,
                changes: result.changes,
                fee: result.fee,
                gain: result.gain,
                rise_pct: null,
              },
              ...waits,
            ]}
          />
          <p className={styles.note}>
            On the later days the law takes less of the discounting: 20% off three years after the
            grant, 30% after five, and none of it on the day a rate changes. Where nothing is
            discounted now, the fee does not fall. The rates of today are taken to stay, and an
            offer at the average is by the time left then. The last column is how much every offer
            above may rise until then before waiting leaves less than refinancing now (below 0: how
            much they have to fall); when the average rate rises too, the fee falls and it may rise
            further.
          </p>
        </>
      )}
      <h2 className={styles.heading}>The bank’s fees</h2>
      <PlannerTable
        label="The bank’s fees"
        columns={lines(heads)}
        rows={[
          by('Operational', (t) => t.fee.operational),
          by('Without ten days’ notice', (t) => t.fee.no_notice),
          by('The CPI’s average rise', (t) => t.fee.index),
          by('Discounting', (t) => t.fee.discounting),
          by('Reduction for the time since the grant', (t) => -t.fee.reduction),
          by('In all, never below 0', (t) => t.fee.total),
        ]}
      />
      <p className={styles.note}>
        {averaged
          .map(
            ({ average, granted, ...t }) =>
              `${short({ ...t, average, granted })}: by an average rate of ${pct(average?.pct)} (${average?.month ?? 'typed'})` +
              (granted === null
                ? '. '
                : `, and ${pct(granted.pct)} when it was granted (${granted.month ?? 'typed'}). `),
          )
          .join('')}
        The order speaks of a loan and not of tracks: here each is a loan of its own, so ₪60 is
        counted for each, and a track whose rate is below the average does not lower another’s fee.
        An estimate, not financial advice: the bank’s own statement decides.
      </p>
      <MortgageRefinanceHistory form={form} />
    </>
  );
}
