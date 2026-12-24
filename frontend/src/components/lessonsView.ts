/** The journal's lessons (LP4, ADR 0153): what the section's views share. */

export const TOO_FEW = 'too few';

/** Monday first, as the backend's weekday 0. */
export const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'] as const;

const MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
] as const;

/** A cell's tint: the up or down colour mixed into the surface by its R, full at 1R. */
export function rTint(r: number): string {
  if (r === 0) return 'transparent';
  const share = Math.round(10 + 40 * Math.min(Math.abs(r), 1));
  const hue = r > 0 ? 'var(--color-gain-fill)' : 'var(--color-loss-fill)';
  return `color-mix(in srgb, ${hue} ${String(share)}%, var(--color-surface))`;
}

/** A month as 'YYYY-MM', moved by `step` months. */
export function shiftMonth(month: string, step: number): string {
  const [y = 1970, m = 1] = month.split('-').map(Number);
  const d = new Date(Date.UTC(y, m - 1 + step, 1));
  return d.toISOString().slice(0, 7);
}

/** 'November 2026'. */
export function monthName(month: string): string {
  const [y = 1970, m = 1] = month.split('-').map(Number);
  return `${MONTHS[m - 1] ?? ''} ${String(y)}`;
}

/**
 * The month's days as weeks of 'YYYY-MM-DD', Monday first, null outside the month. Only UTC
 * arithmetic on the date strings: a day is the backend's (the exchange's), never the display's.
 */
export function monthWeeks(month: string): (string | null)[][] {
  const [y = 1970, m = 1] = month.split('-').map(Number);
  const lead = (new Date(Date.UTC(y, m - 1, 1)).getUTCDay() + 6) % 7;
  const count = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const cells: (string | null)[] = Array.from({ length: lead }, () => null);
  for (let d = 1; d <= count; d++) cells.push(`${month}-${String(d).padStart(2, '0')}`);
  while (cells.length % 7 !== 0) cells.push(null);
  return Array.from({ length: cells.length / 7 }, (_, w) => cells.slice(7 * w, 7 * w + 7));
}

/** Today on the user's own clock, 'YYYY-MM-DD' (not UTC's: after midnight in Israel UTC is
 *  still yesterday). */
export function localToday(now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${String(now.getFullYear())}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}
