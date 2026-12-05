import { formatBarTime, formatClock } from './formatClock.ts';

describe('formatClock', () => {
  it('shows Israel winter time as UTC+2 with zero padding', () => {
    expect(formatClock(new Date('2026-11-22T07:05:09Z'), 'Asia/Jerusalem')).toBe('09:05:09 UTC+2');
  });

  it('shows Israel summer time as UTC+3 and wraps past midnight', () => {
    expect(formatClock(new Date('2026-07-01T22:30:00Z'), 'Asia/Jerusalem')).toBe('01:30:00 UTC+3');
  });

  it('ignores the browser time zone and supports UTC', () => {
    expect(formatClock(new Date('2026-11-22T23:59:59-05:00'), 'UTC')).toBe('04:59:59 UTC+0');
  });
});

describe('formatBarTime', () => {
  it('shows the seconds of a bar off the minute', () => {
    const at = Date.UTC(2026, 10, 20, 14, 30, 5) / 1000;
    expect(formatBarTime(at, 'UTC')).toBe('20/11/2026 14:30:05');
    expect(formatBarTime(at, 'UTC', true)).toBe('Fri 20 Nov 2026 14:30:05');
    expect(formatBarTime(at - 5, 'UTC')).toBe('20/11/2026 14:30');
  });

  it('shows a daily bar as its date and an intraday bar in the display time zone', () => {
    expect(formatBarTime('2026-11-20', 'Asia/Jerusalem')).toBe('20/11/2026');
    // 14:30 UTC is 16:30 in Israel in winter.
    expect(formatBarTime(Date.UTC(2026, 10, 20, 14, 30) / 1000, 'Asia/Jerusalem')).toBe(
      '20/11/2026 16:30',
    );
  });
});
