import { describe, expect, it } from 'vitest';

import {
  centreOn,
  clampWindow,
  indexAt,
  MAX_POINTS,
  MIN_BARS,
  moveWindow,
  outline,
  resizeWindow,
  share,
} from './navigatorMath.ts';

describe("the navigator's arithmetic (UT8)", () => {
  it('maps a bar to a share of the strip and back', () => {
    expect(share(0, 101)).toBe(0);
    expect(share(100, 101)).toBe(1);
    expect(share(25, 101)).toBe(0.25);
    expect(indexAt(0.25, 101)).toBe(25);
    expect(share(0, 1)).toBe(0);
  });

  it('draws the closes in a 0..1 box, the highest at the top, bucketed past MAX_POINTS', () => {
    expect(outline([1, 3, 2])).toBe('0,1 0.5,0 1,0.5');
    expect(outline([5])).toBe('');
    const long = Array.from({ length: 10_000 }, (_, i) => i);
    const points = outline(long).split(' ');
    expect(points.length).toBeLessThanOrEqual(MAX_POINTS + 2);
    expect(points.at(-1)).toBe('1,0'); // the last bar is always drawn
  });

  it('keeps a window from the first bar to half a window past the last', () => {
    expect(clampWindow(-20, 30, 200)).toEqual({ from: 0, to: 50 });
    expect(clampWindow(190, 240, 200)).toEqual({ from: 174, to: 224 });
    expect(clampWindow(50, 100, 200)).toEqual({ from: 50, to: 100 });
  });

  it('moves, centres and resizes a window', () => {
    const w = { from: 50, to: 100 };
    expect(moveWindow(w, 10, 200)).toEqual({ from: 60, to: 110 });
    expect(moveWindow(w, -80, 200)).toEqual({ from: 0, to: 50 });
    expect(centreOn(w, 150, 200)).toEqual({ from: 125, to: 175 });
    expect(resizeWindow(w, 'from', 20, 200)).toEqual({ from: 20, to: 100 });
    expect(resizeWindow(w, 'from', 99, 200)).toEqual({ from: 100 - MIN_BARS, to: 100 });
    expect(resizeWindow(w, 'to', 51, 200)).toEqual({ from: 50, to: 50 + MIN_BARS });
    expect(resizeWindow(w, 'to', 150, 200)).toEqual({ from: 50, to: 150 });
  });
});
