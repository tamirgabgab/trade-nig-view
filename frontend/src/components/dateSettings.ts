/**
 * Settings › Dates & time (DEF2, ADR 0121): how every date and time is written. Display only:
 * values stay 'YYYY-MM-DD' days and UTC seconds. The date functions (`formatDay`, `datesIn`,
 * `formatMonth`, `formatBarTime`, `formatClock`, `parseDay`, `monthCells`) read this one value,
 * set by the settings store at start and on each change, as `format` reads Settings › Numbers.
 */

import { format, oneOf, plural } from './formatNumber.ts';

export const DATE_FORMATS = ['dmy', 'iso', 'mdy', 'named'] as const;
export const CLOCKS = ['24h', '12h'] as const;
export const WEEK_STARTS = ['sunday', 'monday'] as const;
export const SECONDS = ['clock', 'everywhere', 'none'] as const;
/** How far ahead the calendar's .ics export goes, in months (DEF12). */
export const ICS_MONTHS = [3, 6, 12, 24] as const;
export const ICS_EVENT_MIN = [5, 240] as const;

/** The settings document's `dates` (bar its time zone, which the store keeps as `timeZone`). */
export interface DateSettings {
  /** DD/MM/YYYY, YYYY-MM-DD, MM/DD/YYYY or "20 Nov 2026"; a typed date is read the same way. */
  format: (typeof DATE_FORMATS)[number];
  clock: (typeof CLOCKS)[number];
  weekStart: (typeof WEEK_STARTS)[number];
  /** Seconds on the clock and on an event off the minute (today), on every event, or nowhere. */
  seconds: (typeof SECONDS)[number];
  /** Events' times (alerts, news, saves) as "3 min ago" up to a week, the full time on hover. */
  relative: boolean;
  /** The calendar's .ics export (DEF12): a timed event's minutes, and its months ahead. */
  icsEventMin: number;
  icsMonths: (typeof ICS_MONTHS)[number];
}

/** Today's look, so nothing moves until the user changes it. */
export const DATE_DEFAULTS: DateSettings = {
  format: 'dmy',
  clock: '24h',
  weekStart: 'sunday',
  seconds: 'clock',
  relative: false,
  icsEventMin: 30,
  icsMonths: 12,
};

/** Only well-formed date settings survive (from storage or the server); else the default. */
export function sanitizeDates(raw: unknown): DateSettings {
  const r = (typeof raw === 'object' && raw !== null ? raw : {}) as Record<string, unknown>;
  const D = DATE_DEFAULTS;
  return {
    format: oneOf(DATE_FORMATS, r['format'], D.format),
    clock: oneOf(CLOCKS, r['clock'], D.clock),
    weekStart: oneOf(WEEK_STARTS, r['weekStart'], D.weekStart),
    seconds: oneOf(SECONDS, r['seconds'], D.seconds),
    relative: r['relative'] === true,
    icsEventMin:
      typeof r['icsEventMin'] === 'number' &&
      Number.isInteger(r['icsEventMin']) &&
      r['icsEventMin'] >= ICS_EVENT_MIN[0] &&
      r['icsEventMin'] <= ICS_EVENT_MIN[1]
        ? r['icsEventMin']
        : D.icsEventMin,
    icsMonths: ICS_MONTHS.find((m) => m === r['icsMonths']) ?? D.icsMonths,
  };
}

let current: DateSettings = DATE_DEFAULTS;

export function setDateSettings(next: DateSettings): void {
  current = next;
}

/** The date settings the functions write with now. */
export function dateSettings(): DateSettings {
  return current;
}

// prettier-ignore
export const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** A time of day as the clock setting writes it: 16:30 or 4:30 PM (with `:SS` when `secs`). */
export function formatHms(hours: number, minutes: number, secs: number | null): string {
  const pad = (value: number) => String(value).padStart(2, '0');
  const tail = `${pad(minutes)}${secs === null ? '' : `:${pad(secs)}`}`;
  if (current.clock === '24h') return `${pad(hours)}:${tail}`;
  const half = hours % 12 === 0 ? 12 : hours % 12;
  return `${String(half)}:${tail} ${hours < 12 ? 'AM' : 'PM'}`;
}

const MINUTE = 60;
const HOUR = 3600;
const DAY = 86_400;
/** Relative times stop here: older events show their date (the user's answer, DEF2). */
const RELATIVE_UNTIL = 7 * DAY;

/** "just now", "3 min ago", "5 h ago", "2 days ago"; null from a week on (or in the future). */
export function relativeTime(seconds: number, nowSeconds: number): string | null {
  const age = nowSeconds - seconds;
  if (age < 0 || age >= RELATIVE_UNTIL) return null;
  if (age < MINUTE) return 'just now';
  if (age < HOUR) return `${format(Math.floor(age / MINUTE), 'count')} min ago`;
  if (age < DAY) return `${format(Math.floor(age / HOUR), 'count')} h ago`;
  return `${plural(Math.floor(age / DAY), 'day')} ago`;
}
