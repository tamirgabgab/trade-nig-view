import { useMemo } from 'react';

import { formatDay } from './calendar.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { calendarYears, dayReturns, MS_PER_DAY } from './dayReturns.ts';
import styles from './DayCalendar.module.css';
import { format } from './formatNumber.ts';
import { YearSquares } from './YearSquares.tsx';

/** A day this big colours its square fully. */
const FULL = 0.03;

const dayText = (day: number) => formatDay(new Date(day * MS_PER_DAY).toISOString().slice(0, 10));

/**
 * The strategy's net return by session (G3): a row of weeks per year, a square a day, green up and
 * red down, stronger for a bigger day (full at 3%); a square's tooltip adds buy-and-hold's day.
 * Drawn for runs of up to 504 sessions (two years of a stock's); a longer run gets a note instead.
 */
export function DayCalendar({
  days,
  equity,
  held,
  capital,
}: {
  /** The response's `days`, `equity` and `buy_and_hold_equity`, one per bar. */
  days: readonly number[];
  equity: readonly number[];
  held: readonly number[];
  capital: number;
}) {
  const weekStart = useSettingsStore((s) => s.dates.weekStart);
  // Once per run, not on every render (a replay re-renders the panel on each step).
  const [sessions, grid] = useMemo(() => {
    const rows = dayReturns(days, equity, held, capital);
    return [rows.length, calendarYears(rows, weekStart)] as const;
  }, [days, equity, held, capital, weekStart]);
  if (grid === null) {
    return (
      <p className={styles.note}>
        The daily squares are drawn for runs of up to two years of sessions; this one has {sessions}
        .
      </p>
    );
  }
  return (
    <div className={styles.calendar}>
      {grid.years.map((y) => {
        // The days with a return (none after a ruin), worst first.
        const ranked = y.cells
          .map((c) => ({ day: c.day.day, ret: c.day.strategy }))
          .filter((d): d is { day: number; ret: number } => d.ret !== null)
          .sort((a, b) => a.ret - b.ret);
        const worst = ranked[0];
        const best = ranked.at(-1);
        const summary =
          `${String(y.year)}: ${String(y.cells.length)} sessions, ${String(ranked.filter((d) => d.ret > 0).length)} up` +
          (best === undefined || worst === undefined
            ? ''
            : `; best ${format(best.ret, 'fraction', { signed: true })} on ${dayText(best.day)}, worst ${format(worst.ret, 'fraction', { signed: true })} on ${dayText(worst.day)}`);
        return (
          <YearSquares
            key={y.year}
            year={y}
            rows={grid.rows}
            sundayFirst={grid.sundayFirst}
            full={FULL}
            label={`Daily returns ${summary}`}
            value={(d) => d.strategy}
            title={(d) =>
              `${dayText(d.day)}: strategy ${format(d.strategy, 'fraction', { signed: true })}, buy & hold ${format(d.held, 'fraction', { signed: true })}`
            }
          />
        );
      })}
      <p className={styles.note}>
        Each square is a session&apos;s net return: green up, red down, grey flat, full colour at 3
        % (hover: the day, and buy-and-hold&apos;s).
      </p>
    </div>
  );
}
