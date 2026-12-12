import { describe, expect, it } from 'vitest';

import { levelAt } from './alertLine.ts';
import type { Drawing, DrawingType } from './types.ts';

const day = (d: number) => Date.UTC(2026, 10, d) / 1000;
/** Monday 16 to Friday 20 November 2026, then Monday 23: the backend's test week (LP5). */
const TIMES = [16, 17, 18, 19, 20, 23].map(day);

const drawing = (type: DrawingType, points: [number, number][]): Drawing => ({
  id: 'd',
  type,
  points: points.map(([d, price]) => ({ time: day(d), price })),
  style: { line_color: '#2962FF', line_width: 2, line_style: 'solid' },
  props: {},
  locked: false,
  hidden: false,
  z: 0,
  created_at: '',
  updated_at: '',
});

describe('levelAt', () => {
  it('runs a ray across the weekend in bars, as the server does', () => {
    const ray = drawing('ray', [
      [16, 100],
      [20, 120],
    ]);
    expect(levelAt(ray, TIMES, 5, false, null)).toBeCloseTo(125, 9);
    expect(levelAt(ray, TIMES, -1, false, null)).toBeNull();
  });

  it('is straight in log price on a log chart', () => {
    const ray = drawing('ray', [
      [16, 100],
      [18, 121],
    ]);
    expect(levelAt(ray, TIMES, 1, true, null)).toBeCloseTo(110, 9);
    expect(levelAt(ray, TIMES, 1, false, null)).toBeCloseTo(110.5, 9);
  });

  it('ends a trend line and extends an extended line', () => {
    const points: [number, number][] = [
      [17, 105],
      [18, 110],
    ];
    expect(levelAt(drawing('trend_line', points), TIMES, 3, false, null)).toBeNull();
    expect(levelAt(drawing('extended_line', points), TIMES, -1, false, null)).toBeCloseTo(95, 9);
  });

  it('takes a channel edge and a rectangle zone', () => {
    const channel = drawing('parallel_channel', [
      [16, 100],
      [18, 110],
      [17, 95],
    ]);
    expect(levelAt(channel, TIMES, 2, false, 'upper')).toBeCloseTo(110, 9);
    expect(levelAt(channel, TIMES, 2, false, 'lower')).toBeCloseTo(100, 9);
    const box = drawing('rectangle', [
      [19, 80],
      [17, 90],
    ]);
    expect(levelAt(box, TIMES, 2, false, null)).toEqual([80, 90]);
    expect(levelAt(box, TIMES, 4, false, null)).toBeNull();
  });
});
