import { bandRuns } from './bandFill.ts';

describe('bandRuns', () => {
  it('keeps one run while the upper line stays above', () => {
    const runs = bandRuns([
      [0, 10, 20],
      [1, 11, 19],
    ]);
    expect(runs).toEqual([
      {
        down: false,
        points: [
          [0, 10, 20],
          [1, 11, 19],
        ],
      },
    ]);
  });

  it('splits at the exact crossing, both runs ending on it', () => {
    // y grows downward: upper at 10 / lower at 20, then upper at 20 / lower at 10 (crossed)
    const runs = bandRuns([
      [0, 10, 20],
      [2, 20, 10],
    ]);
    expect(runs.map((r) => r.down)).toEqual([false, true]);
    expect(runs[0]?.points.at(-1)).toEqual([1, 15, 15]);
    expect(runs[1]?.points[0]).toEqual([1, 15, 15]);
  });

  it('breaks at a gap and drops a single point', () => {
    const runs = bandRuns([[0, 10, 20], null, [2, 10, 20], [3, 10, 20]]);
    expect(runs).toHaveLength(1);
    expect(runs[0]?.points.map((p) => p[0])).toEqual([2, 3]);
  });
});
