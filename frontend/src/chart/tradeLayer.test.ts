import { describe, expect, it } from 'vitest';

import { tradeSources, type TradeBox } from './tradeLayer.ts';

const COLORS = { up: 'green', down: 'red' };

describe('tradeSources', () => {
  it('puts an arrow at each entry and a dot in the result’s colour at each exit', () => {
    const boxes: TradeBox[] = [
      { entry: 1, exit: 3, entryPrice: 10, exitPrice: 11, side: 'long', ret: 0.1 },
      { entry: 4, exit: 5, entryPrice: 11, exitPrice: 12, side: 'short', ret: -0.09 },
    ];
    const [long, short, won, lost] = tradeSources(boxes, 6, COLORS);
    expect(long).toMatchObject({ color: 'green', shape: 'arrowUp', position: 'belowBar' });
    expect(long?.values).toEqual([null, 1, null, null, null, null]);
    expect(short).toMatchObject({ color: 'red', shape: 'arrowDown', position: 'aboveBar' });
    expect(short?.values).toEqual([null, null, null, null, 1, null]);
    expect(won?.values).toEqual([null, null, null, 1, null, null]);
    expect(lost?.values).toEqual([null, null, null, null, null, 1]);
    expect(lost?.color).toBe('red');
  });

  it('counts a flat trade as a loss, as the backend does', () => {
    const flat = { entry: 0, exit: 1, entryPrice: 1, exitPrice: 1, side: 'long', ret: 0 } as const;
    const [, , won, lost] = tradeSources([flat], 2, COLORS);
    expect(won?.values).toEqual([null, null]);
    expect(lost?.values).toEqual([null, 1]);
  });

  it('draws nothing without trades, and skips bars outside the chart', () => {
    expect(tradeSources([], 5, COLORS)).toEqual([]);
    const out = { entry: -1, exit: 9, entryPrice: 1, exitPrice: 1, side: 'long', ret: 0 } as const;
    expect(tradeSources([out], 3, COLORS).every((s) => s.values.every((v) => v === null))).toBe(
      true,
    );
  });
});
