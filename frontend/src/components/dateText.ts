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
