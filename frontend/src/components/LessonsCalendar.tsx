import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useState } from 'react';

import type { JournalLessons } from '../api/journal.ts';
import { Button } from './Button.tsx';
import own from './LessonsSection.module.css';
import { format } from './formatNumber.ts';
import { monthName, monthWeeks, rTint, shiftMonth, WEEKDAYS } from './lessonsView.ts';

type Day = JournalLessons['days'][number];

/**
 * Each day's total R, the day its outcome closed in the exchange's clock (LP4, ADR 0153), as a
 * month with the previous and the next a click away; a click on a day with a result filters the
 * decisions to that day's (the backend's ids, never a day worked out here).
 */
export function LessonsCalendar({
  days,
  picked,
  pick,
}: {
  days: readonly Day[];
  picked: string | null;
  pick: (day: Day) => void;
}) {
  // The newest result's month until the user moves: a result joined later shows its month.
  const [moved, setMonth] = useState<string | null>(null);
  const month = moved ?? (days.at(-1)?.day ?? new Date().toISOString()).slice(0, 7);
  const at = new Map(days.map((d) => [d.day, d]));
  return (
    <div role="group" aria-label="Results by day" className={own.calendar}>
      <div className={own.month}>
        <Button
          variant="ghost"
          size="sm"
          aria-label="Previous month"
          onClick={() => {
            setMonth(shiftMonth(month, -1));
          }}
        >
          <ChevronLeft size={14} aria-hidden />
        </Button>
        <span aria-live="polite">{monthName(month)}</span>
        <Button
          variant="ghost"
          size="sm"
          aria-label="Next month"
          onClick={() => {
            setMonth(shiftMonth(month, 1));
          }}
        >
          <ChevronRight size={14} aria-hidden />
        </Button>
      </div>
      <table className={own.days} aria-label={`Total R by day, ${monthName(month)}`}>
        <thead>
          <tr>
            {WEEKDAYS.map((w) => (
              <th key={w} scope="col">
                {w}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {monthWeeks(month).map((week, i) => (
            <tr key={i}>
              {week.map((iso, j) => {
                if (iso === null) return <td key={j} />;
                const d = at.get(iso);
                const number = format(Number(iso.slice(8)), 'count');
                if (d === undefined) return <td key={j}>{number}</td>;
                return (
                  <td key={j} style={{ background: rTint(d.total) }}>
                    <button
                      type="button"
                      className={own.day}
                      aria-label={`Decisions of ${iso}`}
                      aria-pressed={picked === iso}
                      title={`${format(d.count, 'count')} decisions`}
                      onClick={() => {
                        pick(d);
                      }}
                    >
                      <span>{number}</span>
                      <span>{format(d.total, 'ratio')}R</span>
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
