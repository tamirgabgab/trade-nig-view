import type { Bar } from '../api/bars.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { localDate } from './formatClock.ts';
import { datesIn } from './calendar.ts';

const DAY = 86_400;

/**
 * The chart's note on how far back an intraday interval goes: the date of its oldest bar, the
 * days from there to the last bar, and how long the provider keeps it when it is limited (older
 * bars exist only where the local cache collected them). An Alpaca series says it is SIP and
 * that older bars load on scrolling back (to `from`: 2016, a coin's 2021).
 */
export function historyDepth(
  interval: string,
  start: number | null,
  windowDays: number | null,
  last: Bar['time'] | undefined,
  zone: string,
  source = '',
  from = '2016',
): string {
  const keeps =
    source === 'alpaca'
      ? `; Alpaca SIP, older bars load as you scroll back (to ${from})`
      : windowDays === null
        ? ''
        : `; the provider keeps ~${String(windowDays)} days`;
  if (start === null || last === undefined) return `${interval}: no data yet${keeps}`;
  const days = Math.max(1, Math.round((barSeconds(last) - start) / DAY));
  const plural = days === 1 ? 'day' : 'days';
  return `${interval} data since ${datesIn(localDate(start, zone))} (${String(days)} ${plural})${keeps}`;
}
