import { describe, expect, it } from 'vitest';

import type { LedgerHolding } from '../api/ledger.ts';
import type { WallChart } from '../api/wall.ts';
import { averageCosts, candlePaths, commonScale, linePath, spanOf, yOf } from './wallView.ts';

const chart = (over: Partial<WallChart>): WallChart => ({
  symbol: 'X',
  base: 100,
  change: 0,
  since: null,
  low: 90,
  high: 120,
  closes: [],
  candles: [],
  pending: false,
  error: null,
  ...over,
});

describe('the scale of a card', () => {
  it('is its own lowest and highest price, near the edges', () => {
    const span = spanOf(chart({}), null);
    expect(span).toEqual({ low: 90, high: 120 });
    expect(yOf(120, { low: 90, high: 120 })).toBe(4);
    expect(yOf(90, { low: 90, high: 120 })).toBe(96);
    // Flat: in the middle, and a cost above or below it is beyond the card.
    expect([50, 80, 20].map((p) => yOf(p, { low: 50, high: 50 }))).toEqual([
      50,
      -Infinity,
      Infinity,
    ]);
  });

  it('is the same percent for all on one scale, whatever the prices', () => {
    const cheap = chart({ base: 10, low: 9, high: 15 }); // -10% to +50%
    const dear = chart({ base: 1000, low: 700, high: 1100 }); // -30% to +10%
    const scale = commonScale([cheap, dear, chart({ base: null, low: null, high: null })]);
    expect(scale?.low).toBeCloseTo(-0.3);
    expect(scale?.high).toBeCloseTo(0.5);
    // A change of +10% is at one height on both cards.
    const spans = [cheap, dear].map((c) => spanOf(c, scale));
    expect(yOf(11, spans[0] ?? { low: 0, high: 0 })).toBeCloseTo(
      yOf(1100, spans[1] ?? { low: 0, high: 0 }),
    );
  });

  it('has no percent for a price that is not positive', () => {
    const spread = chart({ base: -2, low: -5, high: 5 });
    expect(commonScale([spread])).toBeNull();
    expect(spanOf(spread, { low: -0.1, high: 0.1 })).toBeNull();
    expect(spanOf(spread, null)).toEqual({ low: -5, high: 5 });
    // Above zero at the start alone: it does not stretch the scale of the others.
    const crossing = chart({ base: 0.1, low: -4, high: 6 });
    expect(commonScale([chart({}), crossing])).toEqual(commonScale([chart({})]));
    expect(spanOf(crossing, { low: -0.1, high: 0.1 })).toBeNull();
  });
});

describe('the drawing', () => {
  it('is a line from edge to edge', () => {
    expect(linePath([90, 120, 105], { low: 90, high: 120 })).toBe(
      'M0.00 96.00L50.00 4.00L100.00 50.00',
    );
    expect(linePath([90], { low: 90, high: 90 })).toBe('M0.00 50.00L100.00 50.00'); // listed today
  });

  it('is one path of rising candles and one of falling, a doji still seen', () => {
    const { up, down } = candlePaths(
      [
        [100, 120, 90, 110],
        [110, 115, 95, 95],
        [100, 100, 100, 100],
      ],
      { low: 90, high: 120 },
    );
    expect(up.wicks.match(/M/g)).toHaveLength(2);
    expect(up.bodies.match(/Z/g)).toHaveLength(2);
    expect(down.wicks).toMatch(/^M50\.00 /);
    expect(down.bodies.match(/Z/g)).toHaveLength(1);
    const doji = /M[\d.]+ ([\d.]+)H[\d.]+V([\d.]+)H[\d.]+Z$/.exec(up.bodies);
    expect(Number(doji?.[2]) - Number(doji?.[1])).toBeCloseTo(0.8);
  });
});

describe('the average cost', () => {
  const held = (over: Partial<LedgerHolding>) =>
    ({
      account_id: 1,
      symbol: 'AAPL',
      chart_symbol: 'AAPL',
      has_bars: true,
      model: false,
      currency: 'USD',
      units: 10,
      cost: 1000,
      cost_ils: 3500,
      ...over,
    }) as LedgerHolding;
  const currencyOf = (s: string) => (s.endsWith('.TA') ? 'ILS' : 'USD');

  it('is over every real account, weighed by the units; a Model is not held', () => {
    const costs = averageCosts(
      [
        held({}),
        held({ account_id: 2, units: 30, cost: 5000 }),
        held({ account_id: 3, model: true, units: 100, cost: 1 }),
      ],
      currencyOf,
    );
    expect(costs).toEqual(new Map([['AAPL', 150]]));
  });

  it('is in the currency of the bars, and none where it has no such value', () => {
    const costs = averageCosts(
      [
        held({ chart_symbol: 'TEVA.TA', units: 7 }),
        held({ chart_symbol: 'LUMI.TA', cost_ils: null }),
        held({ chart_symbol: 'MSFT', currency: 'ILS' }),
        held({ chart_symbol: 'FUND', has_bars: false }),
      ],
      currencyOf,
    );
    expect(costs).toEqual(new Map([['TEVA.TA', 500]]));
  });
});
