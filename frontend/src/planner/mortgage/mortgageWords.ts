import type { MortgageOption, MortgageResult } from '../../api/mortgage.ts';
import { format } from '../../components/formatNumber.ts';
import { TRACK_TYPES } from '../../store/plannerHomeStore.ts';
import type { MortgageForm } from '../../store/mortgageStore.ts';
import { inline, shekels } from '../plannerFormat.ts';

export const WAYS = { shorter: 'Repay and shorten', lower: 'Repay and lower' } as const;
/** The same two inside a sentence, as what investing is set against. */
export const AGAINST = { shorter: 'a shorter loan', lower: 'lower payments' } as const;
const pct = (value: number) => format(value, 'percent');
const TYPES = new Map<string, string>(TRACK_TYPES);

/** A track of the loan, by its number and its kind. */
export const trackName = (tracks: MortgageForm['tracks'], i: number) => {
  const type = tracks[i]?.type ?? '';
  return `Track ${String(i + 1)}: ${inline(TYPES.get(type) ?? type)}`;
};

/** The tracks (from 0) investing needs the most against, within what the screen shows: the ones to
 *  repay first. */
export function firstToRepay(bars: readonly (number | null)[]): number[] {
  const most = Math.max(...bars.map((bar) => bar ?? -Infinity));
  return bars.flatMap((bar, i) => (bar !== null && most - bar < 0.005 ? [i] : []));
}

/** The answer in one or two sentences. */
export function mortgageStory(result: MortgageResult, yearly: number): string {
  const [shorter, lower] = result.options;
  if (shorter === undefined || lower === undefined) return '';
  const against = (o: MortgageOption, name: string) =>
    o.bar === null
      ? `no return makes investing equal to ${name}`
      : `above ${pct(o.bar.nominal_pct)} a year investing leaves more than ${name}`;
  const more = ({ ahead }: MortgageOption) =>
    `${shekels(Math.abs(ahead))} ${ahead < 0 ? 'less' : 'more'}`;
  return (
    `After the account’s fees, ${against(shorter, AGAINST.shorter)}, and ` +
    `${against(lower, AGAINST.lower)}. At ${pct(yearly)} a year it leaves ${more(shorter)} than ` +
    `the first and ${more(lower)} than the second.`
  );
}
