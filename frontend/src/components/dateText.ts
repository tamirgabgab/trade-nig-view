/**
 * Typed dates as DD/MM/YYYY (the user's format everywhere, ADR 0079). Values stay 'YYYY-MM-DD'
 * (ISO: they sort as dates and are what the API takes); only the text a person reads or types is
 * DD/MM/YYYY (`formatDay` in calendar.ts).
 */

/**
 * 'YYYY-MM-DD' from what was typed: D/M/YYYY with `/`, `.` or `-` between, eight digits
 * (DDMMYYYY) or an ISO day; null when it is not a real date (31/02 is not).
 */
export function parseDay(text: string): string | null {
  const t = text.trim();
  const dmy = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(t) ?? /^(\d{2})(\d{2})(\d{4})$/.exec(t);
  const ymd = /^(\d{4})-(\d{2})-(\d{2})$/.exec(t);
  const parts =
    dmy !== null ? [dmy[1], dmy[2], dmy[3]] : ymd !== null ? [ymd[3], ymd[2], ymd[1]] : null;
  if (parts === null) return null;
  const [day = 0, month = 0, year = 0] = parts.map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  date.setUTCFullYear(year); // a year under 100 is not 19xx
  const iso = date.toISOString().slice(0, 10);
  // The round trip rejects what Date would roll over (31/02 → 03/03).
  return date.getUTCDate() === day && date.getUTCMonth() === month - 1 ? iso : null;
}

/** The text after a key: a `/` added once a day or a month has its two digits, eight pasted
 *  digits split, a separator typed after an added one dropped; a deletion is left as it is. */
export function maskDay(next: string, previous: string): string {
  if (next.length <= previous.length) return next;
  if (/[/.-]{2}$/.test(next)) return next.slice(0, -1);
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

/** 'YYYY-MM' from what was typed: M/YYYY or MM/YYYY (`.` or `-` too), or an ISO month. */
export function parseMonth(text: string): string | null {
  const t = text.trim();
  const my = /^(\d{1,2})[/.-](\d{4})$/.exec(t);
  const ym = /^(\d{4})-(\d{2})$/.exec(t);
  const [month, year] = my ? [Number(my[1]), my[2]] : ym ? [Number(ym[2]), ym[1]] : [0, ''];
  return month >= 1 && month <= 12 ? `${year}-${String(month).padStart(2, '0')}` : null;
}

/** 'YYYY-MM' as it is read: MM/YYYY (as DD/MM/YYYY, ADR 0079). */
export function formatMonth(month: string): string {
  const [year = '', mm = ''] = month.split('-');
  return `${mm}/${year}`;
}

/** The text after a key: a `/` added once the month has its two digits, if they are a month. */
export function maskMonth(next: string, previous: string): string {
  if (next.length <= previous.length) return next;
  return /^(?:0[1-9]|1[0-2])$/.test(next) ? `${next}/` : next; // 2024-05 is typed too
}
