import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useState } from 'react';

import type { JournalLessons } from '../api/journal.ts';
import { Button } from './Button.tsx';
import own from './LessonsSection.module.css';
import { amountsIn, format } from './formatNumber.ts';
import { localToday, monthName, monthWeeks, rTint, shiftMonth, WEEKDAYS } from './lessonsView.ts';

type Day = JournalLessons['days'][number];

/**
 * Each day's total R, the day its outcome closed in the exchange's clock (LP4, ADR 0153), as a
 * month with the previous and the next a click away. A click picks a day: one with a result
 * filters the decisions to that day's (the backend's ids, never a day worked out here), and
 * every day opens its note (XY4); a day with a note is marked, its first line in the tooltip.
 */
export function LessonsCalendar({
  days,
  notes,
  picked,
  pick,
}: {
  days: readonly Day[];
  /** Each noted day's text. */
  notes: ReadonlyMap<string, string>;
  picked: string | null;
  pick: (day: string) => void;
}) {
  // The newest result's month until the user moves; a day picked (the Day note button's too)
  // shows its month, and unpicking it leaves the month as it is.
  const [moved, setMonth] = useState<string | null>(null);
  const [seen, setSeen] = useState(picked);
  if (picked !== seen) {
    setSeen(picked);
    if (picked !== null) setMonth(picked.slice(0, 7));
  }
  const month = moved ?? (days.at(-1)?.day ?? localToday()).slice(0, 7);
  const move = (step: number) => {
    setMonth(shiftMonth(month, step));
  };
  const at = new Map(days.map((d) => [d.day, d]));
  return (
    <div role="group" aria-label="Results by day" className={own.calendar}>
      <div className={own.month}>
        <Button
          variant="ghost"
          size="sm"
          aria-label="Previous month"
          onClick={() => {
            move(-1);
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
            move(1);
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
                const note = notes.get(iso);
                const title = [
                  d === undefined ? null : `${format(d.count, 'count')} decisions`,
                  note === undefined ? null : `Note: ${amountsIn(note.split('\n')[0] ?? '')}`,
                ].filter(Boolean);
                return (
                  <td key={j} style={d === undefined ? undefined : { background: rTint(d.total) }}>
                    <button
                      type="button"
                      className={[own.day, d === undefined ? own.quiet : ''].join(' ')}
                      aria-label={`Decisions of ${iso}`}
                      aria-pressed={picked === iso}
                      title={title.length > 0 ? title.join('\n') : undefined}
                      data-noted={note === undefined ? undefined : 'true'}
                      onClick={() => {
                        pick(iso);
                      }}
                    >
                      <span>{format(Number(iso.slice(8)), 'count')}</span>
                      {d !== undefined && <span>{format(d.total, 'ratio')}R</span>}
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
