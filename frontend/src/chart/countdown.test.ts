import { describe, expect, it } from 'vitest';

import { barCloseAt, formatCountdown } from './countdown.ts';
import { dayStarts } from './sessionBreaks.ts';

const US = {
  timezone: 'America/New_York',
  sessionStart: null,
  type: 'stock',
  cashHours: '09:30-16:00',
  fridayHours: null,
};
const COIN = { ...US, type: 'crypto', timezone: 'UTC' };
/** Wednesday 2026-12-02 14:00 New York (19:00 UTC), the market open. */
const WED_2PM = Date.UTC(2026, 11, 2, 19, 0, 0) / 1000;
const CLOSE = Date.UTC(2026, 11, 2, 21, 0, 0) / 1000;
/** The daily bar of that Wednesday. */
const WED = Date.UTC(2026, 11, 2) / 1000;

describe('the countdown (DEF4)', () => {
  it('counts to the bar’s end, the session’s close at most', () => {
    expect(barCloseAt(WED_2PM - 120, '5m', US, WED_2PM)).toBe(WED_2PM + 180);
    expect(barCloseAt(WED_2PM - 1800, '4h', US, WED_2PM)).toBe(CLOSE);
    expect(barCloseAt(WED, '1D', US, WED_2PM)).toBe(CLOSE);
  });

  it('none in a closed market, on a bar that is over, or on 1W and 1M', () => {
    const night = WED_2PM + 6 * 3600;
    expect(barCloseAt(night - 60, '5m', US, night)).toBeNull();
    expect(barCloseAt(WED_2PM - 600, '5m', US, WED_2PM)).toBeNull();
    expect(barCloseAt(0, '1W', US, WED_2PM)).toBeNull();
    expect(barCloseAt(0, '1M', COIN, WED_2PM)).toBeNull();
    // Yesterday's daily bar before today's first trade: not counted.
    expect(barCloseAt(WED - 86_400, '1D', US, WED_2PM)).toBeNull();
    expect(barCloseAt(WED - 86_400, '1D', COIN, WED_2PM)).toBeNull();
  });

  it('a futures evening session counts to the next day’s 17:00', () => {
    const ES = { ...US, type: 'future', sessionStart: '18:00', cashHours: null };
    const evening = WED_2PM + 5.5 * 3600; // 19:30 New York
    expect(barCloseAt(evening - 60, '5m', ES, evening)).toBe(evening + 240);
    const thu5pm = Date.UTC(2026, 11, 3, 22, 0, 0) / 1000;
    expect(barCloseAt(WED + 86_400, '1D', ES, evening)).toBe(thu5pm);
  });

  it('crypto never closes: its day ends at 00:00 UTC', () => {
    const night = WED_2PM + 6 * 3600;
    expect(barCloseAt(night - 60, '5m', COIN, night)).toBe(night + 240);
    expect(barCloseAt(WED, '1D', COIN, WED_2PM)).toBe(Date.UTC(2026, 11, 3) / 1000);
  });

  it('a pair led by a coin counts as a coin (LP11)', () => {
    const pair = { ...COIN, type: 'pair', calendar: 'always' as const };
    const night = WED_2PM + 6 * 3600;
    expect(barCloseAt(night - 60, '5m', pair, night)).toBe(night + 240);
    expect(barCloseAt(WED, '1D', pair, WED_2PM)).toBe(Date.UTC(2026, 11, 3) / 1000);
  });

  it('writes mm:ss, and h:mm:ss from an hour', () => {
    expect(formatCountdown(65)).toBe('01:05');
    expect(formatCountdown(3 * 3600 + 7)).toBe('3:00:07');
    expect(formatCountdown(-3)).toBe('00:00');
  });
});

describe('session breaks (DEF4)', () => {
  it('mark each bar that opens a day in the zone, never the first', () => {
    const t = (h: number) => Date.UTC(2026, 11, 1, h) / 1000;
    // 03:00 UTC is still the day before in New York: the break is at 05:00 UTC (00:00 there).
    const times = [t(1), t(3), t(5), t(20), t(30)];
    expect(dayStarts(times, 'America/New_York')).toEqual([2, 4]);
    expect(dayStarts(times, 'UTC')).toEqual([4]);
    expect(dayStarts([], 'UTC')).toEqual([]);
  });
});
