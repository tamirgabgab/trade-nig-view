import type { LedgerVar, LossOver, LossUnit } from '../api/ledger.ts';
import { format } from '../components/formatNumber.ts';

/* RM6 (ADR 0236): the words of the VaR's tests, and the loss the reverse stress starts from. */

type Walked = LedgerVar['today'][number];
type Tested = Walked['tested'][number];

export const AHEAD = { day: 'A day', week: 'A week', month: 'A month' } as const;
export const METHOD = { normal: 'Normal', historical: 'Filtered historical' } as const;
const VERDICT = {
  holds: 'Holds',
  low: 'Too low',
  high: 'Too high',
  few: 'Too few to tell',
} as const;

export const verdictText = (t: Tested) =>
  [VERDICT[t.verdict], t.together && 'breaks come together', t.deep && 'ES too low']
    .filter(Boolean)
    .join('; ');

/** A sentence for each number that failed on `walks`. */
export const failures = (walks: Walked[], whose: string): string[] =>
  walks.flatMap((w) =>
    w.tested.flatMap((t) => {
      const name = `${whose}, ${AHEAD[w.ahead].toLowerCase()} (${METHOD[t.method]})`;
      const counts = `broken ${format(t.broken, 'count')} times of ${format(t.periods, 'count')}, ${format(t.expected, 'count')} expected`;
      return [
        ...(t.verdict === 'low' || t.verdict === 'high'
          ? [`${name}: the VaR has been ${VERDICT[t.verdict].toLowerCase()}, ${counts}.`]
          : []),
        ...(t.deep ? [`${name}: the losses beyond the VaR were deeper than the ES.`] : []),
      ];
    }),
  );

export interface Loss {
  text: string;
  unit: LossUnit;
  over: LossOver;
}
export const LOSS: Loss = { text: '20', unit: 'percent', over: 'year' };

/** The loss as the API takes it; null when it cannot be. */
export function lossOf({ text, unit }: Loss): number | null {
  const v = Number(text);
  return text.trim() !== '' && v > 0 && (unit === 'ils' || v <= 100) ? v : null;
}

/** A typed loss in the other unit, of the shekels measured. */
export function lossText(typed: number, covered: number, unit: LossUnit): string {
  return String(
    unit === 'ils'
      ? Math.round((typed / 100) * covered)
      : Math.round((typed / covered) * 1e4) / 100,
  );
}

/** Where the history and the formula tell different stories: twice as often, and by a point. */
export function apart(chance: number, share: number): string | null {
  if (Math.abs(chance - share) < 0.01) return null;
  if (share > 2 * chance)
    return 'It happened far more often than the formula says: crashes are commoner than a Normal law has them.';
  if (chance > 2 * share) return 'It happened far less often than the formula says.';
  return null;
}
