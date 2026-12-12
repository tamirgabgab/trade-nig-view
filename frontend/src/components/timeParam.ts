/** A time param's UTC seconds as its UTC day ('YYYY-MM-DD'; '' while unset, 0). */
export function timeToDay(seconds: number): string {
  return seconds > 0 ? new Date(seconds * 1000).toISOString().slice(0, 10) : '';
}

/** A day as a time param: its 00:00 UTC in seconds (the backend starts at that day's first bar),
 *  0 for none. */
export function dayToTime(day: string): number {
  return day === '' ? 0 : Date.parse(`${day}T00:00:00Z`) / 1000;
}
