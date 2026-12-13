import { formatOffset, zoneOffsetSeconds } from '../chart/timeZone.ts';
import { formatDay, namedDay } from './calendar.ts';
import { dateSettings, formatHms, relativeTime } from './dateSettings.ts';

/**
 * The bottom bar's clock: `16:30:05 UTC+2` in `timeZone` (Israel winter time), or as Settings ›
 * Dates & time says (12 h: `4:30:05 PM`; seconds off: `16:30`). Pure, so it is unit-testable.
 */
export function formatClock(date: Date, timeZone: string): string {
  const offset = zoneOffsetSeconds(Math.floor(date.getTime() / 1000), timeZone);
  const wall = new Date(date.getTime() + offset * 1000);
  const secs = dateSettings().seconds === 'none' ? null : wall.getUTCSeconds();
  return `${formatHms(wall.getUTCHours(), wall.getUTCMinutes(), secs)} ${formatOffset(offset)}`;
}

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

/**
 * A bar's time for people: its day as `formatDay` writes it (`20/11/2026` by default) for a daily+
 * bar ('YYYY-MM-DD'), plus the time of day in `timeZone` for an intraday bar (UTC epoch seconds),
 * by the clock setting, with `:SS` off the minute (1s … 30s bars, always). `weekday` puts the
 * day's name first (`Fri 20 Nov 2026`; `Fri 2026-11-20`, `Fri 11/20/2026`): the Data window's form.
 * `withSeconds` overrides the seconds rule (an event's time, `formatEventTime`).
 */
export function formatBarTime(
  time: string | number,
  timeZone: string,
  weekday = false,
  withSeconds = typeof time === 'number' && time % 60 !== 0,
): string {
  const seconds = typeof time === 'number' ? time : Date.parse(`${time}T00:00:00Z`) / 1000;
  const shift = typeof time === 'number' ? zoneOffsetSeconds(seconds, timeZone) : 0;
  const wall = new Date((seconds + shift) * 1000);
  const iso = wall.toISOString().slice(0, 10);
  // The weekday form keeps the month's name in day-first order (today's "Fri 20 Nov 2026").
  const dayFirst = dateSettings().format === 'dmy' || dateSettings().format === 'named';
  const day = weekday && dayFirst ? namedDay(iso) : formatDay(iso);
  const named = weekday ? `${DAYS[wall.getUTCDay()] ?? ''} ${day}` : day;
  if (typeof time !== 'number') return named;
  // Bars to the second show their seconds; a bar on the minute shows none.
  const secs = withSeconds ? wall.getUTCSeconds() : null;
  return `${named} ${formatHms(wall.getUTCHours(), wall.getUTCMinutes(), secs)}`;
}

/**
 * An event's time (a fired alert, a headline, a save; UTC epoch seconds): as `formatBarTime`, its
 * seconds always ("everywhere"), off the minute (the default) or never ("none"), or "3 min ago" up to a week when it says relative
 * (`now` in epoch seconds; the full time is the caller's tooltip).
 */
export function formatEventTime(time: number, timeZone: string, now: number): string {
  const s = dateSettings();
  const relative = s.relative ? relativeTime(time, now) : null;
  // 'clock' (the default) keeps today's rule: an event off the minute shows its seconds.
  const secs = s.seconds === 'everywhere' || (s.seconds === 'clock' && time % 60 !== 0);
  return relative ?? formatBarTime(time, timeZone, false, secs);
}

/** A bar's date ('YYYY-MM-DD') as the chart shows it: daily bars as they are, intraday bars in
 *  the display time zone. */
export function localDate(time: string | number, zone: string): string {
  if (typeof time === 'string') return time;
  return new Date((time + zoneOffsetSeconds(time, zone)) * 1000).toISOString().slice(0, 10);
}

/** A time the chart hands its formatters: UTC seconds already shifted to the display time zone
 *  (intraday), a 'YYYY-MM-DD' day, or a business day. */
export type ChartTime = number | string | { year: number; month: number; day: number };

function chartDay(time: Exclude<ChartTime, number>): string {
  if (typeof time === 'string') return time;
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${String(time.year)}-${pad(time.month)}-${pad(time.day)}`;
}

/** The crosshair's time label (DEF2): the day as `formatDay` writes it, and an intraday bar's time
 *  of day by the clock setting, with seconds off the minute. */
export function chartTimeLabel(time: ChartTime): string {
  if (typeof time !== 'number') return formatDay(chartDay(time));
  const wall = new Date(time * 1000);
  const secs = time % 60 !== 0 ? wall.getUTCSeconds() : null;
  return `${formatDay(wall.toISOString().slice(0, 10))} ${formatHms(wall.getUTCHours(), wall.getUTCMinutes(), secs)}`;
}

/** A time-of-day tick on the axis by the clock setting (`withSeconds` for second bars); the
 *  axis' year, month and day ticks stay the chart's own short labels (null). */
export function chartTickLabel(
  time: ChartTime,
  timeOfDay: boolean,
  withSeconds: boolean,
): string | null {
  if (!timeOfDay || typeof time !== 'number') return null;
  const wall = new Date(time * 1000);
  return formatHms(
    wall.getUTCHours(),
    wall.getUTCMinutes(),
    withSeconds ? wall.getUTCSeconds() : null,
  );
}

/** A stored run's age, "3 h ago", up to a week; then "on" its date in the display time zone. */
export function computedAgo(at: string, zone: string): string {
  const seconds = Date.parse(at) / 1000;
  return relativeTime(seconds, Date.now() / 1000) ?? `on ${localDate(seconds, zone)}`;
}
