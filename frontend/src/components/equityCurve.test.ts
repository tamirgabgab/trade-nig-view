import { describe, expect, it } from 'vitest';

import type { MonthRow } from '../api/backtest.ts';
import { autoLog, decimate, drawdown, highest, lowest, monthGrid, shade } from './equityCurve.ts';

describe('drawdown', () => {
  it('is each equity against the highest so far', () => {
    const dd = drawdown([100, 110, 99, 121, 0], 100);
    expect(dd.map((d) => Number(d.toFixed(10)))).toEqual([0, 0, -0.1, 0, -1]);
    // From the capital, as the metrics: a first bar below it is already a drawdown.
    expect(drawdown([97, 100, 98], 100).map((d) => Number(d.toFixed(10)))).toEqual([
      -0.03, 0, -0.02,
    ]);
  });
});

describe('lowest and highest', () => {
  it('read a minute history without spreading it into a call', () => {
    const values = Array.from({ length: 300_000 }, (_, i) => Math.sin(i));
    values[123_456] = -5;
    values[234_567] = 7;
    expect(lowest(values)).toBe(-5);
    expect(highest(values)).toBe(7);
  });
});

describe('decimate', () => {
  it('keeps every point that fits', () => {
    expect(decimate([3, 1, 2], 10)).toEqual([0, 1, 2]);
  });

  it('keeps each column’s low and high in order, and both ends', () => {
    const values = [5, 1, 9, 4, 4, 4, 2, 8, 3, 7];
    // Two columns of five: [5,1,9,4,4] keeps 1 (index 1) and 9 (2); [4,2,8,3,7] keeps 2 (6), 8 (7).
    expect(decimate(values, 2)).toEqual([0, 1, 2, 6, 7, 9]);
  });

  it('never drops a spike', () => {
    const values = Array.from({ length: 10_000 }, (_, i) =>
      i === 4321 ? 50 : i === 777 ? -50 : 0,
    );
    const kept = decimate(values, 300);
    expect(kept).toContain(4321);
    expect(kept).toContain(777);
    expect(kept.length).toBeLessThanOrEqual(602);
    expect([...kept].sort((a, b) => a - b)).toEqual(kept);
  });
});

describe('monthGrid', () => {
  const m = (year: number, month: number, strategy: number | null): MonthRow => ({
    year,
    month,
    strategy,
    buy_and_hold: 0,
  });

  it('puts each month in its year and compounds the year', () => {
    const grid = monthGrid([m(2020, 11, 0.1), m(2020, 12, -0.1), m(2021, 1, 0.05)]);
    expect(grid.map((y) => y.year)).toEqual([2020, 2021]);
    expect(grid[0]?.months.map((r) => r?.strategy ?? null)).toEqual([
      ...new Array<null>(10).fill(null),
      0.1,
      -0.1,
    ]);
    expect(grid[0]?.total).toBeCloseTo(1.1 * 0.9 - 1, 12);
    expect(grid[1]?.total).toBeCloseTo(0.05, 12);
  });

  it('has no year total after a ruin', () => {
    expect(monthGrid([m(2020, 1, -1), m(2020, 2, null)])[0]?.total).toBeNull();
  });
});

describe('shade', () => {
  it('grows with the size of the month, capped at a full shade', () => {
    expect(shade(0.05)).toEqual({ tone: 'up', strength: 0.5 });
    expect(shade(-0.2)).toEqual({ tone: 'down', strength: 1 });
    expect(shade(null)).toEqual({ tone: 'none', strength: 0 });
    expect(shade(0)).toEqual({ tone: 'none', strength: 0 });
  });
});

describe('autoLog', () => {
  it('logs a flat strategy beside a buy-and-hold that rose many times over', () => {
    expect(autoLog([100, 101, 102], [100, 600, 2600])).toBe(true);
  });

  it('stays linear when the strategy fills the axis, or a curve is not positive', () => {
    expect(autoLog([100, 300, 2600], [100, 600, 2600])).toBe(false);
    expect(autoLog([100, 101, 102], [100, 0, 2600])).toBe(false);
    expect(autoLog([], [])).toBe(false);
  });
});
