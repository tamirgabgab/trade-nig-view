import { isInterval, isIntraday } from '../api/bars.ts';
import { formatDay } from './calendar.ts';
import { EventTime } from './EventTime.tsx';

/** When a paper account's fill was: its bar's time, or the day of a daily bar, which has no hour
 *  (its time is that day's midnight in UTC, another day in another zone). */
export function FillTime({ time, interval }: { time: number; interval: string | null }) {
  return isInterval(interval) && !isIntraday(interval) ? (
    <span>{formatDay(new Date(time * 1000).toISOString().slice(0, 10))}</span>
  ) : (
    <EventTime time={time} />
  );
}
