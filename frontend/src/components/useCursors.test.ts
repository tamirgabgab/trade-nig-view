import type { Bar } from '../api/bars.ts';
import { cursorPeriod } from './useCursors.ts';

const bars = (...times: Bar['time'][]) =>
  times.map((time) => ({ time, open: 1, high: 1, low: 1, close: 1, volume: 1 }));

describe('cursorPeriod', () => {
  it('goes from the bar one cursor stands on to the other one’s, whichever is earlier', () => {
    const weeks = bars('2026-11-02', '2026-11-09', '2026-11-16');
    const period = { start: '2026-11-02', end: null, over: '2026-11-16' };
    expect(cursorPeriod(weeks, { A: 0, B: 2 })).toEqual({ label: 'A over B', period });
    expect(cursorPeriod(weeks, { A: 2, B: 0 })).toEqual({ label: 'B over A', period });
  });

  it('is nothing on one bar, or while one is outside the bars', () => {
    const week = bars('2026-11-02');
    expect(cursorPeriod(week, { A: 0, B: 0 })).toBeNull();
    expect(cursorPeriod(week, { A: 0, B: null })).toBeNull();
    expect(cursorPeriod([], { A: 0, B: 1 })).toBeNull();
  });
});
