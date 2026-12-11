import type { LeaderboardConfig } from '../api/leaderboard.ts';
import { same, sameWalk } from './leaderboardText.ts';

const FAMILY = { q: 0.1, method: 'bh', alpha: 0.05, block_days: 21, draws: 1000, seed: 0 } as const;
const A = { symbols: ['SPY'], in_sample_years: 10, family: FAMILY } as unknown as LeaderboardConfig;

describe('a leaderboard run’s choices (QB3)', () => {
  it('walks the same rows when only the tests on the family differ', () => {
    const other = { ...A, family: { ...FAMILY, alpha: 0.01 } };
    expect(same(A, other)).toBe(false);
    expect(sameWalk(A, other)).toBe(true);
    expect(sameWalk(A, { ...A, in_sample_years: 3 })).toBe(false);
  });
});
