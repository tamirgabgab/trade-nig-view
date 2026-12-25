import type { ReactNode } from 'react';

import { MONTHS } from './dateSettings.ts';
import styles from './DayCalendar.module.css';
import { MS_PER_DAY, type CalendarYear } from './dayReturns.ts';
import { shade } from './equityCurve.ts';
import { direction, format, inColor } from './formatNumber.ts';

const CELL = 11;
const STEP = CELL + 2;
const LEFT = 30;
const TOP = 16;
const BOTTOM = 18;
/** The columns of the shortest month: a label nearer to the next one's would run into it. */
const MONTH = 4;
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/**
 * A year of days (G3; the portfolio's, WV5): a column a week and a square a day, green up and red
 * down, stronger for a bigger day (full at `full`); a square's tooltip is its `title`. With
 * `months`, each month's return stands under its columns. `onPick`: a click on a square, a shortcut
 * of the pointer: whoever passes it also has a field for the keyboard.
 */
export function YearSquares<T extends { day: number }>({
  year: y,
  rows,
  sundayFirst,
  full,
  label,
  value,
  title,
  marked,
  onPick,
  months,
  caption = y.year,
}: {
  year: CalendarYear<T>;
  /** Of the calendar the year is of: five, or seven with the weekend. */
  rows: number;
  sundayFirst: boolean;
  full: number;
  label: string;
  value: (day: T) => number | null;
  title: (day: T) => string;
  /** A square with a frame around it. */
  marked?: (day: T) => boolean;
  onPick?: ((day: T) => void) | undefined;
  /** Each month's return, January first (null: none). */
  months?: readonly (number | null)[];
  /** Over the squares: the year, or its picker. */
  caption?: ReactNode;
}) {
  const names = sundayFirst ? ['Sun', ...WEEKDAYS.slice(0, 6)] : WEEKDAYS;
  const grid = TOP + rows * STEP;
  // A month's label over the column of its first day, or a little before it when the days begin
  // late in the month, clear of the next label and of the edge.
  const labels: { name: string; x: number; month: number | null | undefined }[] = [];
  let room = y.weeks - MONTH;
  for (let m = 11; m >= 0; m--) {
    const first = y.cells.find((c) => new Date(c.day.day * MS_PER_DAY).getUTCMonth() === m);
    if (first === undefined) continue;
    const column = Math.min(first.column, room);
    room = column - MONTH;
    labels.push({ name: MONTHS[m] ?? '', x: LEFT + column * STEP, month: months?.[m] });
  }
  return (
    <figure className={styles.year}>
      <figcaption className={styles.caption}>{caption}</figcaption>
      <div
        className={styles.scroll}
        tabIndex={0}
        role="group"
        aria-label={`${String(y.year)}'s days, scrolls sideways`}
      >
        <svg
          width={LEFT + y.weeks * STEP}
          height={months === undefined ? grid : grid + BOTTOM}
          role="img"
          aria-label={label}
        >
          {labels.map((l) => (
            <g key={l.name}>
              <text className={styles.label} x={l.x} y={11}>
                {l.name}
              </text>
              {l.month != null && (
                <text className={styles.month} data-dir={direction(l.month)} x={l.x} y={grid + 12}>
                  {inColor(format(l.month, 'fraction', { signed: true }))}
                </text>
              )}
            </g>
          ))}
          {names.slice(0, rows).map((name, row) =>
            row % 2 === 0 ? (
              <text key={name} className={styles.label} x={0} y={TOP + row * STEP + CELL - 2}>
                {name}
              </text>
            ) : null,
          )}
          {y.cells.map(({ row, column, day }) => {
            const { tone, strength } = shade(value(day), full);
            return (
              <rect
                key={day.day}
                className={styles[tone]}
                data-marked={marked?.(day) === true ? '' : undefined}
                data-pick={onPick === undefined ? undefined : ''}
                onClick={() => {
                  onPick?.(day);
                }}
                fillOpacity={tone === 'none' ? 1 : 0.2 + 0.8 * strength}
                x={LEFT + column * STEP}
                y={TOP + row * STEP}
                width={CELL}
                height={CELL}
                rx={2}
              >
                <title>{title(day)}</title>
              </rect>
            );
          })}
        </svg>
      </div>
    </figure>
  );
}
