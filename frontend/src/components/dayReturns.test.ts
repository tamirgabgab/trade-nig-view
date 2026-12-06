import { describe, expect, it } from 'vitest';

import { BACKTEST_1H } from '../test/backtestDaysBody.ts';
import {
  calendarYears,
  dayReturns,
  MAX_CALENDAR_DAYS,
  MAX_CALENDAR_DAYS_ALL_WEEK,
  weekday,
} from './dayReturns.ts';

const day = (iso: string) =>
  Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) / 86_400_000;

describe('dayReturns', () => {
  it("takes each day's last bar against the day before's, from the capital", () => {
    const d1 = day('2024-01-02');
    const d2 = day('2024-01-03');
    const rows = dayReturns([d1, d1, d2, d2], [101, 102, 99, 105], [100, 103, 103, 106], 100);
    expect(rows).toEqual([
      { day: d1, strategy: 102 / 100 - 1, held: 103 / 100 - 1 },
      { day: d2, strategy: 105 / 102 - 1, held: 106 / 103 - 1 },
    ]);
  });

  it("compounds to the engine's months on a real intraday run", () => {
    const r = BACKTEST_1H;
    const rows = dayReturns(r.days, r.equity, r.buy_and_hold_equity, 100_000);
    expect(new Set(rows.map((d) => d.day)).size).toBe(rows.length); // one row a session
    for (const m of r.months) {
      const inMonth = rows.filter((d) => {
        const date = new Date(d.day * 86_400_000);
        return date.getUTCFullYear() === m.year && date.getUTCMonth() + 1 === m.month;
      });
      const grow = (key: 'strategy' | 'held') =>
        inMonth.reduce((g, d) => g * (1 + (d[key] ?? Number.NaN)), 1) - 1;
      expect(grow('strategy')).toBeCloseTo(m.strategy, 12);
      expect(grow('held')).toBeCloseTo(m.buy_and_hold, 12);
    }
  });

  it('has no strategy return after a ruin', () => {
    const rows = dayReturns([1, 2, 3], [50, 0, 0], [100, 100, 100], 100);
    expect(rows.map((r) => r.strategy)).toEqual([-0.5, -1, null]);
  });
});

describe('calendarYears', () => {
  it('puts each day in its week column and weekday row', () => {
    // 2024-01-01 was a Monday; 2025-01-01 a Wednesday.
    const days = ['2024-01-01', '2024-01-05', '2024-01-08', '2025-01-01', '2025-01-06'].map(
      (d) => ({
        day: day(d),
        strategy: 0,
        held: 0,
      }),
    );
    const out = calendarYears(days);
    expect(out?.rows).toBe(5);
    const [y24, y25] = out?.years ?? [];
    expect(y24?.year).toBe(2024);
    expect(y24?.cells.map((c) => [c.column, c.row])).toEqual([
      [0, 0],
      [0, 4],
      [1, 0],
    ]);
    expect(y25?.cells.map((c) => [c.column, c.row])).toEqual([
      [0, 2],
      [1, 0],
    ]);
    expect(y24?.weeks).toBe(53); // Mon 1 Jan to Tue 31 Dec 2024
  });

  it('draws seven rows when the run trades at weekends, and nothing past two years', () => {
    const sat = day('2024-01-06');
    expect(weekday(sat)).toBe(5);
    expect(weekday(day('1965-03-01'))).toBe(0); // a Monday before 1970
    expect(calendarYears([{ day: sat, strategy: 0, held: 0 }])?.rows).toBe(7);
    const run = (n: number, every = 1) =>
      Array.from({ length: n }, (_, i) => ({ day: i * every, strategy: 0, held: 0 }));
    // 1970-01-01 was a Thursday: every 7th day from it is a weekday, never a weekend.
    expect(calendarYears(run(MAX_CALENDAR_DAYS + 1, 7))).toBeNull();
    // A coin's two years are every day (E5): 731 days are drawn, 732 are not.
    expect(calendarYears(run(MAX_CALENDAR_DAYS_ALL_WEEK))?.rows).toBe(7);
    expect(calendarYears(run(MAX_CALENDAR_DAYS_ALL_WEEK + 1))).toBeNull();
    expect(calendarYears([])).toBeNull();
  });

  it('starts a seven-row week on Sunday when told; a five-row week stays Monday first (DEF2)', () => {
    // 2024-01-06 was a Saturday, 2024-01-07 a Sunday, 2024-01-01 a Monday.
    const days = ['2024-01-01', '2024-01-06', '2024-01-07'].map((d) => ({
      day: day(d),
      strategy: 0,
      held: 0,
    }));
    const out = calendarYears(days, 'sunday');
    expect(out?.sundayFirst).toBe(true);
    expect(out?.years[0]?.cells.map((c) => [c.column, c.row])).toEqual([
      [0, 1],
      [0, 6],
      [1, 0],
    ]);
    const weekdays = [{ day: day('2024-01-01'), strategy: 0, held: 0 }];
    expect(calendarYears(weekdays, 'sunday')?.sundayFirst).toBe(false);
  });
});
