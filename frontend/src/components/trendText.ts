import type { Rhythm, TrendPoint } from '../api/trendPortfolio.ts';
import { format, plural } from './formatNumber.ts';

export const RHYTHMS: Record<Rhythm, string> = {
  day: 'Every day',
  week: 'Every week',
  two_weeks: 'Every two weeks',
  month: 'Every month',
  quarter: 'Every quarter',
};

/** Trading days as people say them: 5 "1 week", 63 "3 months", 8 "8 days". */
export const timeText = (days: number): string =>
  days % 21 === 0
    ? plural(days / 21, 'month')
    : days % 5 === 0 && days < 21
      ? plural(days / 5, 'week')
      : plural(days, 'day');

/** "1 month, 3 months; every month". */
export const pointText = (p: TrendPoint): string =>
  `${p.times.map(timeText).join(', ')}; ${RHYTHMS[p.rhythm].toLowerCase()}`;

/** The most times the search and the average read, and their limits (the backend's), in days. */
export const MAX_TIMES = 8;
export const TIME_RANGE = [2, 504] as const;

/** Typed days ("5, 10, 21") as the backend takes them: whole, in the limits, each once, in order;
 *  a string says what is wrong. */
export function timesIn(text: string): number[] | string {
  const typed = text.split(/[\s,]+/).filter((s) => s !== '');
  const days = [...new Set(typed.map(Number))].sort((a, b) => a - b);
  const [low, high] = TIME_RANGE;
  if (days.length === 0 || days.length > MAX_TIMES) {
    return `One to ${format(MAX_TIMES, 'count')} times, in trading days`;
  }
  return days.every((d) => Number.isInteger(d) && d >= low && d <= high)
    ? days
    : `Whole trading days from ${format(low, 'count')} to ${format(high, 'count')}`;
}
