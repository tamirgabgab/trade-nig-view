import type { SeriesAttachedParameter } from 'lightweight-charts';

import { AlertLines } from './alertLines.ts';

/** 1 px a unit of price, down from y = 200; no price below y = 300. */
function layer() {
  const moved = vi.fn();
  const lines = new AlertLines({
    priceToY: (price) => 200 - price,
    height: () => 300,
    priceAt: (y) => (y > 300 ? null : 200 - y),
    round: (price) => Math.round(price * 2) / 2,
    text: (price) => price.toFixed(2),
    colors: () => ({ line: 'gold', background: 'black' }),
  });
  lines.set(
    [
      { id: 'a', level: 100, fixed: false },
      { id: 'plan', level: 50, fixed: true },
    ],
    moved,
  );
  const labels = () => lines.priceAxisViews().map((v) => [v.text(), v.coordinate()]);
  return { lines, moved, labels };
}

describe('AlertLines', () => {
  it('writes each level on the price axis, and none while the chart is a picture', () => {
    const { lines, labels } = layer();
    const requestUpdate = vi.fn();
    lines.attached({ requestUpdate } as unknown as SeriesAttachedParameter);
    expect(labels()).toEqual([
      ['100.00', 100],
      ['50.00', 150],
    ]);
    lines.hide(true);
    expect(lines.priceAxisViews().map((v) => v.visible?.())).toEqual([false, false]);
    expect(requestUpdate).toHaveBeenCalledTimes(1);
  });

  it('writes no level for a line above or below the pane', () => {
    const { lines } = layer();
    lines.set([-101, 0, 200, 201].map((level) => ({ id: String(level), level, fixed: false })));
    expect(lines.priceAxisViews().map((v) => v.visible?.())).toEqual([false, true, true, false]);
  });

  it('finds the nearest line within 6 px, a plan\u2019s too, which does not drag', () => {
    const { lines } = layer();
    expect(lines.at(106)).toBe('a');
    expect(lines.at(107)).toBeNull();
    expect(lines.at(149)).toBe('plan');
    expect(lines.grips({ x: 10, y: 101 })).toBe(true);
    expect(lines.grips({ x: 10, y: 150 })).toBe(false);
    expect(lines.grab({ x: 10, y: 150 })).toBe(false);
  });

  it('drags to the tick, shows the level on the way and tells it once let go', () => {
    const { lines, moved, labels } = layer();
    expect(lines.grab({ x: 10, y: 101 })).toBe(true);
    lines.move({ x: 10, y: 89.7 });
    expect(labels()[0]).toEqual(['110.50', 89.5]);
    expect(moved).not.toHaveBeenCalled();
    lines.drop(true);
    expect(moved.mock.calls).toEqual([['a', 110.5]]);
    expect(labels()[0]).toEqual(['110.50', 89.5]); // there until the alerts are read again
  });

  it('a slip of the hand, Esc, or a way out and back changes nothing', () => {
    const { lines, moved, labels } = layer();
    lines.grab({ x: 10, y: 100 });
    lines.move({ x: 12, y: 103 }); // under a click's slop
    lines.drop(true);
    lines.grab({ x: 10, y: 100 });
    lines.move({ x: 10, y: 60 });
    lines.drop(false);
    lines.grab({ x: 10, y: 100 });
    lines.move({ x: 10, y: 60 });
    lines.move({ x: 10, y: 100 });
    lines.drop(true);
    expect(moved).not.toHaveBeenCalled();
    expect(labels()[0]).toEqual(['100.00', 100]);
  });

  it('keeps the last level above zero, and lets go of an alert that is gone', () => {
    const { lines, moved, labels } = layer();
    lines.grab({ x: 10, y: 100 });
    lines.move({ x: 10, y: 190 });
    lines.move({ x: 10, y: 250 }); // below zero
    lines.move({ x: 10, y: 400 }); // off the pane
    expect(labels()[0]).toEqual(['10.00', 190]);
    lines.set([{ id: 'a', level: 101, fixed: false }]); // read again meanwhile: still held
    expect(labels()).toEqual([['10.00', 190]]);
    lines.set([]); // it fired
    lines.drop(true);
    expect(moved).not.toHaveBeenCalled();
  });
});
