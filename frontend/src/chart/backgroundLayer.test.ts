import { backgroundRuns, outsideRuns } from './backgroundLayer.ts';

describe('backgroundRuns', () => {
  it('joins equal neighbours and skips zeros and gaps', () => {
    expect(backgroundRuns([null, 1, 1, 0, -1, -1, 1, null, 1], 'b', 'o')).toEqual([
      { start: 1, end: 2, color: 'b' },
      { start: 4, end: 5, color: 'o' },
      { start: 6, end: 6, color: 'b' },
      { start: 8, end: 8, color: 'b' },
    ]);
    expect(backgroundRuns([], 'b', 'o')).toEqual([]);
  });
});

describe('outsideRuns', () => {
  it('shades the bars outside every regular session, run by run', () => {
    const sessions: [number, number][] = [
      [100, 200],
      [1100, 1200],
    ];
    const times = [40, 60, 100, 150, 199, 200, 260, 1000, 1100, 1250];
    expect(outsideRuns(times, sessions, 'grey')).toEqual([
      { start: 0, end: 1, color: 'grey' },
      { start: 5, end: 7, color: 'grey' }, // after one close and before the next open
      { start: 9, end: 9, color: 'grey' },
    ]);
  });

  it('shades nothing without extended bars', () => {
    expect(outsideRuns([100, 150], [[100, 200]], 'grey')).toEqual([]);
  });
});
