import type { CalendarEvent } from '../api/calendar.ts';
import type { Today } from '../api/today.ts';

/** Coming up lists the nearest; the calendar has them all. */
export const SHOWN = 8;
export const nearest = ({ events }: Today['upcoming']) => events.slice(0, SHOWN);

export const eventKey = (e: CalendarEvent) => [e.date, e.kind, e.symbol, e.source, e.title].join();

/** The Calendar card's events that Coming up does not show already. */
export function notIn(events: readonly CalendarEvent[], shown: readonly CalendarEvent[]) {
  const keys = new Set(shown.map(eventKey));
  return events.filter((e) => !keys.has(eventKey(e)));
}
