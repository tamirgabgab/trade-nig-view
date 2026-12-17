import { tailPoints } from './leadTail.ts';

describe('tailPoints', () => {
  it('places each value on its bar slot from the start, inside the range', () => {
    expect(tailPoints([5, 6, null, 8], 10, 0, 100)).toEqual([
      [10, 5],
      [11, 6],
      [13, 8],
    ]);
  });

  it('keeps one slot beyond each edge, so the line reaches the border', () => {
    expect(tailPoints([1, 2, 3, 4, 5], 10, 12, 12)).toEqual([
      [11, 2],
      [12, 3],
      [13, 4],
    ]);
  });
});
