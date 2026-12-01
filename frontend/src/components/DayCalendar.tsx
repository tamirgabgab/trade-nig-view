import type { CSSProperties } from 'react';

import { calendarYears, type DayReturn } from './dayReturns.ts';
import styles from './DayCalendar.module.css';
import { shade } from './equityCurve.ts';

const CELL = 11;
const STEP = CELL + 2;
const LEFT = 30;
const TOP = 16;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
/** A day this big colours its square fully. */
const FULL = 0.03;

const pct = (v: number | null) => (v === null ? '—' : `${(v * 100).toFixed(2)}%`);
const iso = (day: number) => new Date(day * 86_400_000).toISOString().slice(0, 10);

/**
 * The strategy's net return by session (G3): a row of weeks per year, a square a day, green up and
 * red down, stronger for a bigger day (full at 3 %); a square's tooltip adds buy-and-hold's day.
 * Drawn for runs of up to two years of sessions.
 */
export function DayCalendar({ days }: { days: readonly DayReturn[] }) {
  const grid = calendarYears(days);
  if (grid === null) return null;
  const height = TOP + grid.rows * STEP;
  return (
    <div className={styles.calendar}>
      {grid.years.map((y) => {
        const traded = y.cells.filter((c) => c.day.strategy !== null);
        const up = traded.filter((c) => (c.day.strategy ?? 0) > 0).length;
        const best = traded.reduce<(typeof traded)[number] | null>(
          (a, c) => (a === null || (c.day.strategy ?? 0) > (a.day.strategy ?? 0) ? c : a),
          null,
        );
        const worst = traded.reduce<(typeof traded)[number] | null>(
          (a, c) => (a === null || (c.day.strategy ?? 0) < (a.day.strategy ?? 0) ? c : a),
          null,
        );
        const summary =
          `${String(y.year)}: ${String(y.cells.length)} sessions, ${String(up)} up` +
          (best === null || worst === null
            ? ''
            : `; best ${pct(best.day.strategy)} on ${iso(best.day.day)}, worst ${pct(worst.day.strategy)} on ${iso(worst.day.day)}`);
        // A month's label over the column of its first day.
        const labels = MONTHS.map((name, m) => {
          const first = y.cells.find((c) => new Date(c.day.day * 86_400_000).getUTCMonth() === m);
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
                {WEEKDAYS.slice(0, grid.rows).map((name, row) =>
                  row % 2 === 0 ? (
                    <text key={name} className={styles.label} x={0} y={TOP + row * STEP + CELL - 2}>
                      {name}
                    </text>
                  ) : null,
                )}
                {y.cells.map(({ row, column, day }) => {
                  const { tone, strength } = shade(day.strategy, FULL);
                  const style = {
                    fillOpacity: tone === 'none' ? 1 : 0.2 + 0.8 * strength,
                  } as CSSProperties;
                  return (
                    <rect
                      key={day.day}
                      className={styles[tone]}
                      style={style}
                      x={LEFT + column * STEP}
                      y={TOP + row * STEP}
                      width={CELL}
                      height={CELL}
                      rx={2}
                    >
                      <title>{`${iso(day.day)}: strategy ${pct(day.strategy)}, buy & hold ${pct(day.held)}`}</title>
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
