import type { MortgageHistory, MortgageOption, MortgageSweep } from '../../api/mortgage.ts';
import { format } from '../../components/formatNumber.ts';
import { percent, signedShekels, span } from '../plannerFormat.ts';
import { quantile } from '../sampleStats.ts';
import { AGAINST } from './mortgageWords.ts';

type After = MortgageOption['after'];
type Window = MortgageSweep['windows'][number];

/** How a start is measured: what investing leaves above repaying, or its yearly return above the
 *  one it needed. */
export type Measure = 'ahead' | 'points';
export const MEASURES: readonly (readonly [Measure, string])[] = [
  ['ahead', 'Shekels of the start’s day'],
  ['points', 'Yearly return above the needed one, in points'],
];

const pct = (value: number) => format(value, 'percent');
/** A value of a measure on screen. */
export const shown = (measure: Measure, value: number) =>
  measure === 'ahead' ? signedShekels(value) : format(value, 'number', { signed: true });

/** Each start's measure; one that no return makes equal has no needed return. */
export const valuesOf = (windows: readonly Window[], after: After, measure: Measure): number[] =>
  windows.flatMap(({ ways }) => {
    const way = ways.find((w) => w.after === after);
    if (way === undefined) return [];
    if (measure === 'ahead') return [way.ahead];
    return way.bar_pct === null ? [] : [way.earned_pct - way.bar_pct];
  });

/** The starts whose two measures disagree: the money passed the return it needed and still left
 *  less, or the other way round (the payments saved went in later, at other prices). */
export const disagree = (windows: readonly Window[], after: After): number =>
  windows.filter(({ ways }) => {
    const way = ways.find((w) => w.after === after);
    return way && way.bar_pct !== null && way.ahead > 0 !== way.earned_pct > way.bar_pct;
  }).length;

/** All the starts, then the thirds of them by the Bank of Israel rate on their day (none when it
 *  never moved). */
export function byRate(windows: readonly Window[]): { name: string; windows: readonly Window[] }[] {
  const rates = windows.map((w) => w.rate_pct).sort((a, b) => a - b);
  const [low, high] = [quantile(rates, 1 / 3), quantile(rates, 2 / 3)];
  const thirds = [
    {
      name: `Bank of Israel rate up to ${pct(low)}`,
      windows: windows.filter((w) => w.rate_pct <= low),
    },
    {
      name: `Rate above ${pct(low)}, up to ${pct(high)}`,
      windows: windows.filter((w) => w.rate_pct > low && w.rate_pct <= high),
    },
    { name: `Rate above ${pct(high)}`, windows: windows.filter((w) => w.rate_pct > high) },
  ].filter((g) => g.windows.length > 0);
  return [{ name: 'All the starts', windows }, ...(thirds.length > 1 ? thirds : [])];
}

/** How the starts of loans of one length came out: the share with investing ahead, the value a tenth
 *  are below, the middle, and the one a tenth are above. Null: no start. */
export function spreadOf(values: readonly number[]) {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const at = (q: number) => quantile(sorted, q);
  return {
    ahead: values.filter((v) => v > 0).length / values.length,
    low: at(0.1),
    middle: at(0.5),
    high: at(0.9),
  };
}

/** The lengths with a start, the loan's own first. */
export const lengthsOf = ({ sweeps, own }: MortgageHistory): MortgageSweep[] =>
  sweeps
    .filter((s) => s.windows.length > 0)
    .sort((a, b) => Number(b.months === own) - Number(a.months === own) || a.months - b.months);

/** The answer in a sentence: the loan's own length, or the shortest there is history for. */
export function historyStory(history: MortgageHistory, after: After): string {
  const sweep = lengthsOf(history)[0];
  const got = sweep && spreadOf(valuesOf(sweep.windows, after, 'ahead'));
  if (!sweep || !got) return '';
  const count = format(sweep.windows.length, 'count');
  return (
    `Of ${count} loans of ${span(sweep.months)} in history, investing left more than ` +
    `${AGAINST[after]} in ${percent(got.ahead)}; a tenth of them ended below ` +
    `${signedShekels(got.low)}.` +
    (sweep.months === history.own ? '' : ` There is no history for ${span(history.own)}.`)
  );
}

/** A start as the file has it, at every length. */
export const FIELDS = [
  'months',
  'start',
  'bank_of_israel_pct',
  'shorter_fee',
  'shorter_investing_ahead',
  'shorter_return_needed_pct',
  'shorter_return_earned_pct',
  'lower_fee',
  'lower_investing_ahead',
  'lower_return_needed_pct',
  'lower_return_earned_pct',
] as const;
export const historyFile = ({ sweeps }: MortgageHistory) =>
  sweeps.flatMap(({ months, windows }) =>
    windows.map(({ start, rate_pct, ways }) => {
      const [shorter, lower] = ways;
      return {
        months,
        start,
        bank_of_israel_pct: rate_pct,
        shorter_fee: shorter?.fee ?? null,
        shorter_investing_ahead: shorter?.ahead ?? null,
        shorter_return_needed_pct: shorter?.bar_pct ?? null,
        shorter_return_earned_pct: shorter?.earned_pct ?? null,
        lower_fee: lower?.fee ?? null,
        lower_investing_ahead: lower?.ahead ?? null,
        lower_return_needed_pct: lower?.bar_pct ?? null,
        lower_return_earned_pct: lower?.earned_pct ?? null,
      };
    }),
  );
