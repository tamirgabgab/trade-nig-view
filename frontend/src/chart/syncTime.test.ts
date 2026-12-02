import type { Bar } from '../api/bars.ts';
import {
  barAtSpan,
  barSpan,
  barStarts,
  closedBy,
  fromTimeRange,
  intervalSeconds,
  logicalAt,
  timeAt,
  toTimeRange,
} from './syncTime.ts';

const HOUR = 3600;
const DAY = 86_400;
/** New York in September: UTC-4. */
const NY = -4 * HOUR;
/** 2026-09-28, 00:00 UTC (a Monday). */
const D = Date.UTC(2026, 8, 28) / 1000;

const bar = (time: Bar['time']): Bar => ({ time, open: 1, high: 1, low: 1, close: 1, volume: 0 });

/** AAPL's regular hours as 1h bars, 9:30 to 15:30 New York (13:30 to 19:30 UTC), on two days. */
const HOURS = [0, 1].flatMap((day) =>
  Array.from({ length: 7 }, (_, h) => D + day * DAY + 13.5 * HOUR + h * HOUR),
);
const DAYS = ['2026-09-25', '2026-09-28', '2026-09-29', '2026-09-30'];
const dailyStarts = barStarts(DAYS.map(bar), NY);
const H = HOUR;

describe('syncTime', () => {
  it('knows each interval’s nominal length', () => {
    expect(intervalSeconds('5s')).toBe(5);
    expect(intervalSeconds('1m')).toBe(60);
    expect(intervalSeconds('90m')).toBe(5400);
    expect(intervalSeconds('4h')).toBe(4 * HOUR);
    expect(intervalSeconds('1D')).toBe(DAY);
    expect(intervalSeconds('1W')).toBe(7 * DAY);
  });

  it('starts a daily bar at its exchange’s midnight and an intraday bar at its second', () => {
    expect(dailyStarts[1]).toBe(D + 4 * HOUR); // 00:00 in New York
    expect(barStarts([bar(D + 13.5 * HOUR)], NY)).toEqual([D + 13.5 * HOUR]);
  });

  it('ends a bar at the next one’s start or one interval after its own, whichever is first', () => {
    expect(barSpan(HOURS, 0, H)).toEqual([HOURS[0], HOURS[1]]);
    // The session's last bar ends one hour after it starts, not at the next morning's open.
    expect(barSpan(HOURS, 6, H)).toEqual([D + 19.5 * H, D + 20.5 * H]);
    // Friday's daily bar ends at Saturday's midnight, not at Monday's.
    expect(barSpan(dailyStarts, 0, DAY)).toEqual([D - 3 * DAY + 4 * H, D - 2 * DAY + 4 * H]);
  });

  it('marks the first overlapping bar: a day’s first hour, an hour’s day', () => {
    const monday = barSpan(dailyStarts, 1, DAY);
    expect(barAtSpan(HOURS, H, monday)).toBe(0);
    expect(barAtSpan(HOURS, H, barSpan(dailyStarts, 2, DAY))).toBe(7);
    expect(barAtSpan(dailyStarts, DAY, barSpan(HOURS, 3, H))).toBe(1);
    expect(barAtSpan(dailyStarts, DAY, barSpan(HOURS, 13, H))).toBe(2);
  });

  it('marks the last bar before when that market was closed, none before the history', () => {
    // Wednesday has no hourly bars: as of then, Tuesday's last hour.
    expect(barAtSpan(HOURS, H, barSpan(dailyStarts, 3, DAY))).toBe(13);
    // Friday is before the hourly history.
    expect(barAtSpan(HOURS, H, barSpan(dailyStarts, 0, DAY))).toBeNull();
    // An hour in the night between two sessions: the evening's last bar.
    expect(barAtSpan(HOURS, H, [D + DAY + 2 * H, D + DAY + 3 * H])).toBe(6);
  });

  it('counts the bars a replay cutoff has closed', () => {
    // Monday's last hour has ended (20:30 UTC): Monday's daily bar is still open until midnight.
    const evening = barSpan(HOURS, 6, H)[1];
    expect(closedBy(dailyStarts, DAY, evening)).toBe(1);
    // Tuesday's first hour has ended: Monday is closed.
    expect(closedBy(dailyStarts, DAY, barSpan(HOURS, 7, H)[1])).toBe(2);
    expect(closedBy(HOURS, H, evening)).toBe(7);
    expect(closedBy(HOURS, H, D)).toBe(0);
  });

  it('maps a time to the chart’s x: inside a bar, at a night, beyond the history', () => {
    expect(logicalAt(HOURS, H, HOURS[2] ?? 0)).toBe(1.5);
    expect(logicalAt(HOURS, H, (HOURS[2] ?? 0) + H / 2)).toBe(2);
    // The night after Monday's last bar: the boundary between bars 6 and 7.
    expect(logicalAt(HOURS, H, D + DAY)).toBe(6.5);
    expect(logicalAt(HOURS, H, (HOURS[0] ?? 0) - 2 * H)).toBe(-2.5);
    expect(logicalAt(HOURS, H, D + DAY + 20.5 * H + 3 * H)).toBe(16.5);
    expect(logicalAt([], H, D)).toBe(0);
  });

  it('maps an x back to its time (the inverse, everywhere but at a night)', () => {
    // A deterministic sweep of fractional indexes, from before the first to after the last bar.
    for (const starts of [HOURS, dailyStarts]) {
      const length = starts === HOURS ? H : DAY;
      for (let x = -5; x <= starts.length + 5; x += 0.37) {
        expect(logicalAt(starts, length, timeAt(starts, length, x))).toBeCloseTo(x, 9);
      }
    }
  });

  it('carries the room after the last bar in bars, not in time', () => {
    // The daily chart ends 3 bars past its last one; the hourly chart ends at its own end too.
    const daily = toTimeRange(dailyStarts, DAY, { from: 0.5, to: 3 + 0.5 + 3 });
    expect(daily.ahead).toBe(3);
    expect(daily.to).toBe(barSpan(dailyStarts, 3, DAY)[1]);
    const hourly = fromTimeRange(HOURS, H, daily);
    expect(hourly.to).toBe(logicalAt(HOURS, H, daily.to) + 3);
    expect(hourly.from).toBe(logicalAt(HOURS, H, daily.from));
    // A view inside the history has no room ahead, and none is added.
    const past = toTimeRange(HOURS, H, { from: 1, to: 5 });
    expect(past.ahead).toBe(0);
    expect(fromTimeRange(HOURS, H, past)).toEqual({ from: 1, to: 5 });
  });
});
