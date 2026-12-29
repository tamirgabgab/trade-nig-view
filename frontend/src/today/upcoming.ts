import type { CalendarEvent } from '../api/calendar.ts';

export const eventKey = (e: CalendarEvent) => [e.date, e.kind, e.symbol, e.source, e.title].join();

/** The Calendar card's events that Coming up does not have already. */
export function notIn(events: readonly CalendarEvent[], shown: readonly CalendarEvent[]) {
  const keys = new Set(shown.map(eventKey));
  return events.filter((e) => !keys.has(eventKey(e)));
}
