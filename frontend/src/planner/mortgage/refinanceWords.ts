import type { RefinancedTrack, RefinanceHistory, RefinanceResult } from '../../api/mortgage.ts';
import { formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import { newType, type MortgageForm } from '../../store/mortgageStore.ts';
import { percent, shekels, span } from '../plannerFormat.ts';
import { spreadOf } from './mortgageStarts.ts';

type RefinanceStart = RefinanceHistory['sweeps'][number]['starts'][number];

const pct = (value: number | null | undefined, signed = false) =>
  format(value, 'percent', { signed });

/** A rate as its loan is quoted: prime's is the spread on it. */
const quoted = (prime: boolean, value: number | null | undefined) =>
  prime && value !== null && value !== undefined ? `Prime ${pct(value, true)}` : pct(value);

/** A refinanced track's rate now and its offer, quoted, and whether each is prime. */
export function ratesOf(row: RefinancedTrack, form: MortgageForm) {
  const track = form.tracks[row.track];
  const was = track?.type === 'prime';
  const is = track !== undefined && newType(track, track.to) === 'prime';
  return {
    now: quoted(was, was ? track.rate : row.rate_pct),
    offer: quoted(is, row.offer_pct),
    decides: row.pays_below_pct === null ? 'No rate' : quoted(is, row.pays_below_pct),
    prime: is,
  };
}

/** "Track 1 gains by itself; tracks 2 and 3 do not." Empty when they are all alike. */
function apart(tracks: readonly RefinancedTrack[]): string {
  const [gain, lose] = [true, false].map((up) =>
    tracks.filter((t) => t.gain > 0 === up).map((t) => String(t.track + 1)),
  );
  if (!gain?.length || !lose?.length) return '';
  const s = (all: string[]) => (all.length > 1 ? 's' : '');
  return (
    ` Track${s(gain)} ${gain.join(' and ')} ${gain.length > 1 ? 'gain by themselves' : 'gains by itself'}; ` +
    `track${s(lose)} ${lose.join(' and ')} ${lose.length > 1 ? 'do' : 'does'} not.`
  );
}

/** The answer in two or three sentences. */
export function refinanceStory(result: RefinanceResult): string {
  const { gain, day, fee, costs, cash, payment, back_months: back } = result;
  const [was, is] = payment;
  const paid = `${shekels(fee)} of fees${costs > 0 ? ` and ${shekels(costs)} of other costs` : ''}`;
  const less = was - is;
  const month =
    Math.abs(less) < 0.005
      ? 'The next payment stays the same'
      : `The next payment ${less > 0 ? 'falls' : 'rises'} by ${shekels(Math.abs(less))}`;
  return (
    `Refinancing ${gain < 0 ? 'loses' : 'gains'} ${shekels(Math.abs(gain))} after ${paid}, in the ` +
    `value of ${formatDay(day)}. ${month}` +
    (cash === 0
      ? '.'
      : back === null
        ? ', and what is paid on the day never comes back.'
        : `, and what is paid on the day is back after ${span(back)}.`) +
    apart(result.tracks)
  );
}

/** All the starts, then those whose average rate fell since the loan's was set and the others. */
export function byMove(starts: readonly RefinanceStart[]) {
  const fell = starts.filter((s) => s.moved_pct < 0);
  const others = starts.filter((s) => s.moved_pct >= 0);
  return [
    { name: 'All the starts', starts },
    { name: 'The average rate fell since', starts: fell },
    { name: 'It rose, or stayed', starts: others },
  ].filter((g) => g.starts.length > 0);
}

export const gainsOf = (starts: readonly RefinanceStart[]) => starts.map((s) => s.gain);

/** The sweep looked at: `years` after the grant, or the nearest the loan's own age. */
export const sweepAt = ({ sweeps, years: own }: RefinanceHistory, years: number | null) =>
  sweeps.find((s) => s.years === years) ??
  sweeps.reduce((near, s) => (Math.abs(s.years - own) < Math.abs(near.years - own) ? s : near));

export function historySentence(history: RefinanceHistory): string {
  const { years, starts } = sweepAt(history, null);
  const got = spreadOf(gainsOf(starts));
  if (got === null) return '';
  return (
    `Of ${format(starts.length, 'count')} loans refinanced after ${span(12 * years)}, ` +
    `${percent(got.ahead)} gained; half of them ` +
    (got.middle < 0
      ? `lost more than ${shekels(-got.middle)}.`
      : `gained less than ${shekels(got.middle)}.`)
  );
}

/** A start as the file has it, at every age. */
export const HISTORY_FIELDS = [
  'years',
  'taken',
  'refinanced',
  'rate_pct',
  'offer_pct',
  'average_moved_points',
  'fee',
  'gain',
] as const;
export const refinanceFile = ({ sweeps }: RefinanceHistory) =>
  sweeps.flatMap(({ years, starts }) =>
    starts.map((s) => ({
      years,
      taken: s.taken,
      refinanced: s.day,
      rate_pct: s.rate_pct,
      offer_pct: s.offer_pct,
      average_moved_points: s.moved_pct,
      fee: s.fee,
      gain: s.gain,
    })),
  );
