import { useMemo } from 'react';

import { formatDay } from './calendar.ts';
import { MONTHS } from './dateSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { calendarYears, dayReturns, MS_PER_DAY } from './dayReturns.ts';
import styles from './DayCalendar.module.css';
import { shade } from './equityCurve.ts';
import { format } from './formatNumber.ts';

const CELL = 11;
const STEP = CELL + 2;
const LEFT = 30;
const TOP = 16;
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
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
  const height = TOP + grid.rows * STEP;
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
        // A month's label over the column of its first day.
        const labels = MONTHS.map((name, m) => {
          const first = y.cells.find((c) => new Date(c.day.day * MS_PER_DAY).getUTCMonth() === m);
          return first === undefined ? null : { name, column: first.column };
        }).filter((l) => l !== null);
        return (
          <figure key={y.year} className={styles.year}>
            <figcaption className={styles.caption}>{y.year}</figcaption>
            <div
              className={styles.scroll}
              tabIndex={0}
              role="group"
              aria-label={`${String(y.year)}'s days, scrolls sideways`}
            >
              <svg
                width={LEFT + y.weeks * STEP}
                height={height}
                role="img"
                aria-label={`Daily returns ${summary}`}
              >
                {labels.map((l) => (
                  <text key={l.name} className={styles.label} x={LEFT + l.column * STEP} y={11}>
                    {l.name}
                  </text>
                ))}
                {(grid.sundayFirst ? ['Sun', ...WEEKDAYS.slice(0, 6)] : WEEKDAYS)
                  .slice(0, grid.rows)
                  .map((name, row) =>
                    row % 2 === 0 ? (
                      <text
                        key={name}
                        className={styles.label}
                        x={0}
                        y={TOP + row * STEP + CELL - 2}
                      >
                        {name}
                      </text>
                    ) : null,
                  )}
                {y.cells.map(({ row, column, day }) => {
                  const { tone, strength } = shade(day.strategy, FULL);
                  return (
                    <rect
                      key={day.day}
                      className={styles[tone]}
                      fillOpacity={tone === 'none' ? 1 : 0.2 + 0.8 * strength}
                      x={LEFT + column * STEP}
                      y={TOP + row * STEP}
                      width={CELL}
                      height={CELL}
                      rx={2}
                    >
                      <title>{`${dayText(day.day)}: strategy ${format(day.strategy, 'fraction', { signed: true })}, buy & hold ${format(day.held, 'fraction', { signed: true })}`}</title>
                    </rect>
                  );
                })}
              </svg>
            </div>
          </figure>
        );
      })}
      <p className={styles.note}>
        Each square is a session&apos;s net return: green up, red down, grey flat, full colour at 3
        % (hover: the day, and buy-and-hold&apos;s).
      </p>
    </div>
  );
}
