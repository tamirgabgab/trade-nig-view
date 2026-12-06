import { formatBarTime, formatEventTime } from './formatClock.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { useNow } from './useNow.ts';

/** An event's time (UTC epoch seconds): as Settings › Dates & time says, "3 min ago" up to a week
 *  when relative (refreshed each minute), the full time on hover (DEF2). */
export function EventTime({ time }: { time: number }) {
  const zone = useDisplayTimeZone();
  const now = useNow(60_000);
  return (
    <time dateTime={new Date(time * 1000).toISOString()} title={formatBarTime(time, zone)}>
      {formatEventTime(time, zone, now.getTime() / 1000)}
    </time>
  );
}
