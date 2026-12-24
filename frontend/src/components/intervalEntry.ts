import { isInterval, isSecondInterval, type Interval } from '../api/bars.ts';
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
 * The interval typed, or null: `15` and `15m` are minutes, `60` and `240` the hours they make, `4h`,
 * `30s`, and `D`, `W` or `M` with or without its 1. Only after a number does the case of an m count:
 * `1m` is a minute and `1M` a month.
 */
export function parseInterval(text: string): Interval | null {
  const [, count = '', unit = ''] = /^(\d*)([smhdw]?)$/i.exec(text.trim()) ?? [];
  const n = Number(count);
  const minutes = count !== '' && (unit === '' || unit === 'm');
  const typed = minutes
    ? n % 60 === 0
      ? `${String(n / 60)}h`
      : `${String(n)}m`
    : count === '' || /[dwm]/i.test(unit)
      ? `${String(count === '' ? 1 : n)}${unit.toUpperCase()}`
      : `${String(n)}${unit.toLowerCase()}`;
  return isInterval(typed) ? typed : null;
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
