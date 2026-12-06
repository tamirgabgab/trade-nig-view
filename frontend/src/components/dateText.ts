/**
 * Typed dates in the format of Settings › Dates & time (DD/MM/YYYY by default, ADR 0079; DEF2,
 * ADR 0121). Values stay 'YYYY-MM-DD' (ISO: they sort as dates and are what the API takes); only
 * the text a person reads or types follows the setting (`formatDay` in calendar.ts). An ISO day is
 * always read, whatever the format.
 */
import { dateSettings, MONTHS } from './dateSettings.ts';

/** 'YYYY-MM-DD' of a day, month and year, or null when it is not a real date (31/02 is not). */
function realDay(day: number, month: number, year: number): string | null {
  const date = new Date(Date.UTC(year, month - 1, day));
  date.setUTCFullYear(year); // a year under 100 is not 19xx
  // The round trip rejects what Date would roll over (31/02 → 03/03).
  return date.getUTCDate() === day && date.getUTCMonth() === month - 1
    ? date.toISOString().slice(0, 10)
    : null;
}

/**
 * 'YYYY-MM-DD' from what was typed: an ISO day always; otherwise the set format's order of day and
 * month (D/M/YYYY or M/D/YYYY, with `/`, `.` or `-` between, or eight digits), or "20 Nov 2026"
 * (the named format, which also reads D/M/YYYY); null when it is not a real date.
 */
export function parseDay(text: string): string | null {
  const t = text.trim();
  const ymd = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(t);
  if (ymd !== null) return realDay(Number(ymd[3]), Number(ymd[2]), Number(ymd[1]));
  const format = dateSettings().format;
  if (format === 'iso') {
    const digits = /^(\d{4})(\d{2})(\d{2})$/.exec(t);
    return digits === null
      ? null
      : realDay(Number(digits[3]), Number(digits[2]), Number(digits[1]));
  }
  const named = /^(\d{1,2})\s+([a-z]{3})[a-z]*\.?\s+(\d{4})$/i.exec(t);
  if (named !== null) {
    const month = MONTHS.findIndex((m) => m.toLowerCase() === named[2]?.toLowerCase()) + 1;
    return month === 0 ? null : realDay(Number(named[1]), month, Number(named[3]));
  }
  const parts =
    /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(t) ?? /^(\d{2})(\d{2})(\d{4})$/.exec(t);
  if (parts === null) return null;
  const [first, second, year] = [Number(parts[1]), Number(parts[2]), Number(parts[3])];
  return format === 'mdy' ? realDay(second, first, year) : realDay(first, second, year);
}

/** The text after a key: a separator added once a part has its digits (`/`, or `-` for ISO),
 *  eight pasted digits split, a separator typed after an added one dropped; a deletion, and a
 *  named day ("20 Nov 2026"), are left as they are. */
export function maskDay(next: string, previous: string): string {
  if (next.length <= previous.length || /[a-z ]/i.test(next)) return next;
  if (/[/.-]{2}$/.test(next)) return next.slice(0, -1);
  if (dateSettings().format === 'iso' || /^\d{4}-/.test(next)) {
    if (/^\d{8}$/.test(next)) return `${next.slice(0, 4)}-${next.slice(4, 6)}-${next.slice(6)}`;
    const parts = next.split('-');
    const last = parts.at(-1) ?? '';
    const full = parts.length === 1 ? /^\d{4}$/.test(last) : /^\d{2}$/.test(last);
    return parts.length < 3 && full ? `${next}-` : next;
  }
  if (/^\d{8}$/.test(next)) return `${next.slice(0, 2)}/${next.slice(2, 4)}/${next.slice(4)}`;
  const parts = next.split(/[/.-]/);
  return parts.length < 3 && /^\d{2}$/.test(parts.at(-1) ?? '') ? `${next}/` : next;
}

const DAY_MS = 86_400_000;

/** Every day from `first` to `last` ('YYYY-MM-DD', inclusive); `weekdaysOnly`: Monday to Friday. */
export function daysBetween(first: string, last: string, weekdaysOnly = false): string[] {
  const out: string[] = [];
  for (
    let t = Date.parse(`${first}T00:00:00Z`);
    t <= Date.parse(`${last}T00:00:00Z`);
    t += DAY_MS
  ) {
    const weekday = new Date(t).getUTCDay();
    if (!weekdaysOnly || (weekday !== 0 && weekday !== 6)) {
      out.push(new Date(t).toISOString().slice(0, 10));
    }
  }
  return out;
}

/** 'HH:MM' (24 hours) from what was typed: H:MM, HH:MM, HHMM or H.MM; null when it is not a time
 *  of day (UX2: a time field reads the same on every machine, never "--:-- --"). */
export function parseClock(text: string): string | null {
  const m = /^(\d{1,2})[:.]?(\d{2})$/.exec(text.trim());
  if (m === null) return null;
  const [hours, minutes] = [Number(m[1]), Number(m[2])];
  if (hours > 23 || minutes > 59) return null;
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`;
}

/** The text after a key: a `:` added once the hours have their two digits, if they are an hour. */
export function maskClock(next: string, previous: string): string {
  if (next.length <= previous.length) return next;
  return /^(?:[01]\d|2[0-3])$/.test(next) ? `${next}:` : next;
}

/** 'YYYY-MM' from what was typed: M/YYYY or MM/YYYY (`.` or `-` too), an ISO month, or
 *  "Nov 2026". */
export function parseMonth(text: string): string | null {
  const t = text.trim();
  const my = /^(\d{1,2})[/.-](\d{4})$/.exec(t);
  const ym = /^(\d{4})-(\d{2})$/.exec(t);
  const named = /^([a-z]{3})[a-z]*\.?\s+(\d{4})$/i.exec(t);
  const byName =
    named === null ? 0 : MONTHS.findIndex((m) => m.toLowerCase() === named[1]?.toLowerCase()) + 1;
  const [month, year] = my
    ? [Number(my[1]), my[2]]
    : ym
      ? [Number(ym[2]), ym[1]]
      : named
        ? [byName, named[2]]
        : [0, ''];
  return month >= 1 && month <= 12 ? `${year ?? ''}-${String(month).padStart(2, '0')}` : null;
}

/** How a typed month is written, for a field's placeholder and its error. */
export function monthPattern(): string {
  const f = dateSettings().format;
  return f === 'iso' ? 'YYYY-MM' : f === 'named' ? 'Mon YYYY' : 'MM/YYYY';
}

/** 'YYYY-MM' as the date format writes a month: MM/YYYY (DD/MM/YYYY and MM/DD/YYYY), YYYY-MM
 *  (ISO) or "Nov 2026" (named). */
export function formatMonth(month: string): string {
  const [year = '', mm = ''] = month.split('-');
  const format = dateSettings().format;
  if (format === 'iso') return month;
  if (format === 'named') return `${MONTHS[Number(mm) - 1] ?? ''} ${year}`;
  return `${mm}/${year}`;
}

/** The text after a key: a `/` added once the month has its two digits, if they are a month (in
 *  the formats that write MM/YYYY). */
export function maskMonth(next: string, previous: string): string {
  if (
    next.length <= previous.length ||
    (dateSettings().format !== 'dmy' && dateSettings().format !== 'mdy')
  )
    return next;
  return /^(?:0[1-9]|1[0-2])$/.test(next) ? `${next}/` : next; // 2024-05 is typed too
}
