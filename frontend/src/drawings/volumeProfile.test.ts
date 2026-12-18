import type { Bar } from '../api/bars.ts';
import { volumeProfile } from './volumeProfile.ts';

const bar = (low: number, high: number, volume: number, up = true): Bar => ({
  time: 0,
  open: up ? low : high,
  high,
  low,
  close: up ? high : low,
  volume,
});

describe('volumeProfile', () => {
  it('spreads each bar evenly over its range, up and down apart', () => {
    // Span 10..14 in 4 rows of 1: the first bar covers rows 0-1, the second rows 1-3.
    const p = volumeProfile([bar(10, 12, 200), bar(11, 14, 300, false)], 0, 1, 4);
    expect(p?.rows.map((r) => [r.low, r.high])).toEqual([
      [10, 11],
      [11, 12],
      [12, 13],
      [13, 14],
    ]);
    expect(p?.rows.map((r) => r.up)).toEqual([100, 100, 0, 0]);
    expect(p?.rows.map((r) => r.down)).toEqual([0, 100, 100, 100]);
    expect(p?.total).toBe(500);
    expect(p?.poc).toBe(1);
  });

  it('puts a one-price bar in its row, the top edge in the row above and the high in the top row', () => {
    const p = volumeProfile(
      [bar(10, 14, 0), bar(10, 14, 4), bar(11, 11, 7), bar(14, 14, 5)],
      0,
      3,
      4,
    );
    expect(p?.rows.map((r) => r.up)).toEqual([1, 1 + 7, 1, 1 + 5]);
  });

  it('counts close == open as up, and has one row when the window is one price', () => {
    const flat: Bar = { time: 0, open: 5, high: 5, low: 5, close: 5, volume: 9 };
    const p = volumeProfile([flat, flat], 0, 1, 24);
    expect(p?.rows).toEqual([{ low: 5, high: 5, up: 18, down: 0 }]);
    expect([p?.poc, p?.valueLow, p?.valueHigh]).toEqual([0, 0, 0]);
  });

  it('grows the value area towards the bigger neighbour, up on a tie', () => {
    // Row volumes 10, 30, 50, 30, 5 (total 125, 70% = 87.5): POC 2; 30 above ties 30 below,
    // so up first (80), then down (110).
    const rows = [10, 30, 50, 30, 5].map((v, k) => bar(k, k + 1, v));
    const p = volumeProfile(rows, 0, 4, 5);
    expect([p?.poc, p?.valueLow, p?.valueHigh]).toEqual([2, 1, 3]);
    // At the top edge only the row below can join (9 of 14 < 70%, so the 2 joins).
    const top = volumeProfile(
      [3, 2, 9].map((v, k) => bar(k, k + 1, v)),
      0,
      2,
      3,
    );
    expect([top?.poc, top?.valueLow, top?.valueHigh]).toEqual([2, 1, 2]);
  });

  it('keeps every unit of volume and ignores the bars outside the window (random bars)', () => {
    let seed = 7;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let trial = 0; trial < 200; trial++) {
      const bars = Array.from({ length: 2 + Math.floor(random() * 60) }, () => {
        const low = 50 + random() * 50;
        const high = random() < 0.1 ? low : low + random() * 10;
        return bar(low, high, Math.floor(random() * 1000), random() < 0.5);
      });
      const to = Math.floor(random() * bars.length);
      const p = volumeProfile(bars, 0, to, 1 + Math.floor(random() * 30));
      const want = bars.slice(0, to + 1).reduce((a, b) => a + b.volume, 0);
      if (p === null) {
        expect(want).toBe(0);
        continue;
      }
      expect(p.total).toBeCloseTo(want, 6);
      const held = p.rows.slice(p.valueLow, p.valueHigh + 1).reduce((a, r) => a + r.up + r.down, 0);
      expect(held).toBeGreaterThanOrEqual(0.7 * p.total - 1e-6);
      // Later bars change nothing.
      const changed = [
        ...bars.slice(0, to + 1),
        ...bars.slice(to + 1).map((b) => ({ ...b, volume: 1e9 })),
      ];
      expect(volumeProfile(changed, 0, to, p.rows.length)).toEqual(p);
    }
  });

  it('is null without volume in the window', () => {
    expect(volumeProfile([bar(1, 2, 0)], 0, 0)).toBeNull();
    expect(volumeProfile([], 0, 5)).toBeNull();
  });
});
