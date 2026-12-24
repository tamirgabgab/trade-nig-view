/** Pure helpers for the date picker. Days are 'YYYY-MM-DD' strings, which sort as dates. */
import type { Bar } from '../api/bars.ts';
import { toZoneSeconds } from '../chart/timeZone.ts';
import { dateSettings, MONTHS } from './dateSettings.ts';
import { amountsIn } from './formatNumber.ts';

/**
 * Each day with bars, as the chart shows it (intraday bars in `zone`), and the index of its last
 * bar, in date order. One pass with the cached zone offsets.
 */
export function dayEnds(bars: readonly Bar[], zone: string): Map<string, number> {
  const seconds = toZoneSeconds(
    bars.map((bar) => (typeof bar.time === 'number' ? bar.time : 0)),
    zone,
  );
  const ends = new Map<string, number>();
  bars.forEach((bar, i) => {
    const day =
      typeof bar.time === 'string'
        ? bar.time
        : new Date((seconds[i] ?? 0) * 1000).toISOString().slice(0, 10);
    ends.set(day, i); // a later bar of the same day keeps the day's place, updates its index
  });
  return ends;
}

/** 'YYYY-MM-DD' as Settings › Dates & time writes it: DD/MM/YYYY (ADR 0079, the default),
 *  YYYY-MM-DD, MM/DD/YYYY or "20 Nov 2026" (DEF2). */
export function formatDay(day: string): string {
  const [year = '', month = '', date = ''] = day.split('-');
  switch (dateSettings().format) {
    case 'iso':
      return day;
    case 'mdy':
      return `${month}/${date}/${year}`;
    case 'named':
      return namedDay(day);
    default:
      return `${date}/${month}/${year}`;
  }
}

/** 'YYYY-MM-DD' as "20 Nov 2026". */
export function namedDay(day: string): string {
  const [year = '', month = '', date = ''] = day.split('-');
  return `${String(Number(date))} ${MONTHS[Number(month) - 1] ?? ''} ${year}`;
}

/** How a typed day is written, for a field's placeholder and its error. */
export function dayPattern(): string {
  const f = dateSettings().format;
  return f === 'iso'
    ? 'YYYY-MM-DD'
    : f === 'mdy'
      ? 'MM/DD/YYYY'
      : f === 'named'
        ? 'D Mon YYYY'
        : 'DD/MM/YYYY';
}

/** The backend's text for the screen: every 'YYYY-MM-DD' in it as `formatDay` writes it, and its
 *  amounts hidden while Hide amounts is on (`amountsIn`, QW5); the rest as it is. */
export function datesIn(text: string): string {
  return amountsIn(text.replace(/\b\d{4}-\d{2}-\d{2}\b/g, (day) => formatDay(day)));
}

/** The day `count` calendar days after `day` (negative: before). */
export function addDays(day: string, count: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + count * 86_400_000).toISOString().slice(0, 10);
}

/** The first day of the month `count` months after `day`'s month. */
export function addMonths(day: string, count: number): string {
  const [year = 0, month = 1] = day.split('-').map(Number);
  return new Date(Date.UTC(year, month - 1 + count, 1)).toISOString().slice(0, 10);
}

/** The week's days from its first (Settings › Dates & time: Sunday or Monday). */
export function weekdays(): string[] {
  const days = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'];
  return dateSettings().weekStart === 'monday' ? [...days.slice(1), 'Su'] : days;
}

/** A month view from the week's first day: `null` for the blanks before the 1st, then each day. */
export function monthCells(year: number, month: number): (string | null)[] {
  const shift = dateSettings().weekStart === 'monday' ? 1 : 0;
  const lead = (new Date(Date.UTC(year, month - 1, 1)).getUTCDay() - shift + 7) % 7;
  const count = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const prefix = `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}-`;
  return [
    ...Array.from({ length: lead }, () => null),
    ...Array.from({ length: count }, (_, i) => `${prefix}${String(i + 1).padStart(2, '0')}`),
  ];
}

/**
 * The available day nearest `day` in `direction`: the first on or after it (+1) or the last on or
 * before it (-1); past the end of `days` (sorted, unique), the nearest the other way.
 */
export function snapDay(
  days: readonly string[],
  day: string,
  direction: 1 | -1,
): string | undefined {
  const after = days.find((d) => d >= day);
  const before = days.findLast((d) => d <= day);
  return direction === 1 ? (after ?? before) : (before ?? after);
}
