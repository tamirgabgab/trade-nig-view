import type { MortgageOption, MortgageResult } from '../../api/mortgage.ts';
import { format } from '../../components/formatNumber.ts';
import type { MortgageForm } from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { shekels } from '../plannerFormat.ts';
import { PlannerTable } from '../PlannerTable.tsx';
import { AGAINST, firstToRepay, trackName } from './mortgageWords.ts';

const pct = (value: number | null | undefined) => format(value, 'percent');

/** The same money to each track (MG3): the return investing needs against each, at the Bank of
 *  Israel rate assumed and a point below and above it. */
export function MortgageTracks({
  result,
  form,
  after,
}: {
  result: MortgageResult;
  form: MortgageForm;
  after: MortgageOption['after'];
}) {
  const rows = result.tracks.map((t, i) => ({
    ...t,
    name: trackName(form.tracks, i),
    way: t.ways.find((w) => w.after === after),
  }));
  const [down, same, up] = result.rates_pct;
  const at = (rate: number | undefined, k: number, note: string) =>
    [
      `Needed at ${pct(rate)}${note}`,
      ({ way }: (typeof rows)[number]) => pct(way?.bars[k]),
    ] as const;
  const first = firstToRepay(rows.map((r) => r.way?.bars[1] ?? null));
  return (
    <>
      <h2 className={styles.heading}>Which track to repay first</h2>
      {rows.length > 1 && first.length > 0 && (
        <p className={styles.story}>
          {first.map((i) => rows[i]?.name).join(' and ')}
          {first.length > 1 ? ' are' : ' is'} the hardest to beat: investing needs{' '}
          {pct(rows[first[0] ?? 0]?.way?.bars[1])} a year against {first.length > 1 ? 'them' : 'it'}
          .
        </p>
      )}
      <PlannerTable
        label="Which track to repay first"
        columns={[
          ['Track', (r) => <span className={styles.wraps}>{r.name}</span>],
          ['Repaid', (r) => shekels(r.amount)],
          ['The bank’s fee', (r) => shekels(r.way?.fee)],
          [...at(down, 0, '')],
          [...at(same, 1, ', as assumed')],
          [...at(up, 2, '')],
        ]}
        rows={rows}
      />
      <p className={styles.note}>
        The yearly return investing needs against {AGAINST[after]}, when the same money goes to one
        track alone (all of a track with less left). The rates are the Bank of Israel’s after the
        repayment: a point up or down moves prime, and a variable rate, linked or not, at its next
        change.{' '}
        {form.tracks.some((t) => t.type === 'variable_linked') &&
          'A linked rate follows the real yield of bonds: over five years its average has moved by about 0.04 points for each point of the Bank of Israel’s, so its outer columns are a rough estimate. '}
        An average rate typed above is the picked track’s alone.
      </p>
    </>
  );
}
