import type { CalendarEvent } from '../api/calendar.ts';
import { Badge } from './Badge.tsx';
import { formatDay } from './calendar.ts';
import { format } from './formatNumber.ts';
import { daysUntil } from './useChartMarks.ts';

const NAMES: Partial<Record<CalendarEvent['kind'], string>> = {
  earnings: 'Earnings',
  dividend: 'Ex-dividend',
  split: 'Split',
  early_close: 'Half day',
};

/** The chip by the legend (LP2): the symbol's next event, which has no bar yet. */
export function NextEventChip({ event, today }: { event: CalendarEvent | null; today: string }) {
  const name = event === null ? undefined : NAMES[event.kind];
  if (event === null || name === undefined) return null;
  const days = daysUntil(event.date, today);
  const when = days === 0 ? 'today' : days === 1 ? 'tomorrow' : `in ${format(days, 'count')} days`;
  const yahoo = event.unofficial ? ' (Yahoo, unofficial, may move)' : '';
  return (
    <Badge title={`${name} on ${formatDay(event.date)}${yahoo}`}>
      {name} {when}
    </Badge>
  );
}
