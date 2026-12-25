/** Pure parts of the backtest's Calendar tab (G3, ADR 0075). */

export interface DayReturn {
  /** Days since 1970-01-01 (UTC), the engine's own day of the bar (`days` in the response). */
  day: number;
  /** Null after a ruin (no capital left to return on). */
  strategy: number | null;
  held: number;
}

/**
 * Each day's net return by the engine's rule for a period (`research._by_period`): the day's last
 * equity against the day before's last, the capital for the first day. Compounded over a month's
 * days, they give the engine's month.
 */
export function dayReturns(
  days: readonly number[],
  equity: readonly number[],
  held: readonly number[],
  capital: number,
): DayReturn[] {
  const out: DayReturn[] = [];
  let e0 = capital;
  let h0 = capital;
  days.forEach((day, i) => {
    if (days[i + 1] === day) return; // not the day's last bar
    const e1 = equity[i] ?? Number.NaN;
    const h1 = held[i] ?? Number.NaN;
    out.push({ day, strategy: e0 > 0 ? e1 / e0 - 1 : null, held: h1 / h0 - 1 });
    e0 = e1;
    h0 = h1;
  });
  return out;
}

/** The longest run the day calendar draws: two years of sessions (of a market open at weekends,
 * a coin's (E5): two years of days). */
export const MAX_CALENDAR_DAYS = 504;
export const MAX_CALENDAR_DAYS_ALL_WEEK = 731;

export interface CalendarYear<T extends { day: number } = DayReturn> {
  year: number;
  /** Week columns, the first holding 1 January. */
  weeks: number;
  cells: { row: number; column: number; day: T }[];
}

export interface Calendar<T extends { day: number } = DayReturn> {
  rows: number;
  sundayFirst: boolean;
  years: CalendarYear<T>[];
}

export const MS_PER_DAY = 86_400_000;
/** Monday 0 … Sunday 6 (1970-01-01 was a Thursday). */
export const weekday = (day: number) => (((day + 3) % 7) + 7) % 7; // before 1970 too

/**
 * The days by year, a column a week and a row a weekday: five rows (Monday to Friday), or seven
 * when the run trades at weekends, from the week's first day (`sundayFirst`, Settings › Dates &
 * time; a five-row week is always Monday first). Null when there are more than two years of
 * sessions.
 */
export function calendarYears<T extends { day: number }>(
  days: readonly T[],
  weekStart: 'sunday' | 'monday' = 'monday',
): Calendar<T> | null {
  const rows = days.some((d) => weekday(d.day) > 4) ? 7 : 5;
  const most = rows === 7 ? MAX_CALENDAR_DAYS_ALL_WEEK : MAX_CALENDAR_DAYS;
  if (days.length === 0 || days.length > most) return null;
  const sundayFirst = rows === 7 && weekStart === 'sunday';
  const place = (day: number) => (sundayFirst ? (weekday(day) + 1) % 7 : weekday(day));
  const years = new Map<number, CalendarYear<T>>();
  for (const d of days) {
    const year = new Date(d.day * MS_PER_DAY).getUTCFullYear();
    const jan1 = Date.UTC(year, 0, 1) / MS_PER_DAY;
    let y = years.get(year);
    if (y === undefined) {
      const dec31 = Date.UTC(year, 11, 31) / MS_PER_DAY;
      y = { year, weeks: Math.floor((dec31 - jan1 + place(jan1)) / 7) + 1, cells: [] };
      years.set(year, y);
    }
    const row = place(d.day);
    if (row < rows) {
      y.cells.push({ row, column: Math.floor((d.day - jan1 + place(jan1)) / 7), day: d });
    }
  }
  return { rows, sundayFirst, years: [...years.values()].sort((a, b) => a.year - b.year) };
}
