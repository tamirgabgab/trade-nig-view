import { useCalendar, type CalendarEvent } from '../api/calendar.ts';
import type { SymbolInfo } from '../api/market.ts';
import { addDays } from './calendar.ts';
import { localDate } from './formatClock.ts';
import { useNow } from './useNow.ts';

/** Three months. */
export const EVENT_DAYS = 92;

/** A symbol's known events from its exchange's today, the nearest first; `none`: what to say with
 *  none of them (the quick look, QW6, and the symbol's page, WV7). */
export function useSymbolEvents({ symbol, timezone }: SymbolInfo): {
  events: readonly CalendarEvent[];
  none: string;
} {
  const today = localDate(useNow(null).getTime() / 1000, timezone);
  const { data, isError, isPending } = useCalendar({
    start: today,
    end: addDays(today, EVENT_DAYS),
    symbols: [symbol],
    kinds: ['earnings', 'dividend', 'split'],
  });
  return {
    events: data?.events ?? [],
    none: isError
      ? 'Its events could not be read'
      : isPending || data.pending.length > 0
        ? 'Reading its events…'
        : 'No known event in the next 3 months',
  };
}
