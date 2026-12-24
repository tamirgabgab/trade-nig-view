import { INTERVALS, isInterval, isSecondInterval, type Interval } from '../api/bars.ts';
import type { SymbolInfo } from '../api/market.ts';
import { hasMinuteBars } from '../api/synthetic.ts';
import { isBareKeyOutsideField } from './keyTarget.ts';

/** A comma typed outside a field, or its key on a Hebrew layout (ת): the interval field (QW6). */
export function opensInterval(event: KeyboardEvent): boolean {
  return (
    (event.key === ',' || (event.code === 'Comma' && !event.shiftKey)) &&
    isBareKeyOutsideField(event)
  );
}

/**
 * The interval typed, or null: a number alone or with an m is minutes (`60` and `240` are the hours
 * they make); else its name in any case, a letter alone being one of it (`D` is 1D). So `1m` is a
 * minute, and `1M` and a lone m are the month.
 */
export function parseInterval(text: string): Interval | null {
  const typed = text.trim();
  const minutes = /^(\d+)m?$/.exec(typed)?.[1];
  if (minutes !== undefined) {
    const n = Number(minutes);
    const name = n % 60 === 0 ? `${String(n / 60)}h` : `${String(n)}m`;
    return isInterval(name) ? name : null;
  }
  const name = (/^\d/.test(typed) ? typed : `1${typed}`).toLowerCase();
  return INTERVALS.findLast((i) => i.toLowerCase() === name) ?? null; // the last: 1M, not 1m
}

/** The interval typed for `info`'s chart, or what is wrong with it. */
export function readInterval(
  text: string,
  info: SymbolInfo | undefined,
): { interval: Interval } | { error: string } {
  const interval = parseInterval(text);
  if (interval === null) {
    const typed = text.trim();
    return { error: typed === '' ? 'Type an interval.' : `There is no “${typed}” interval.` };
  }
  if (isSecondInterval(interval) && info?.hasSeconds !== true) {
    return { error: 'This symbol has no bars to the second.' };
  }
  if (interval.endsWith('m') && info !== undefined && !hasMinuteBars(info)) {
    return { error: 'A synthetic symbol has 1h bars at the finest.' };
  }
  return { interval };
}
