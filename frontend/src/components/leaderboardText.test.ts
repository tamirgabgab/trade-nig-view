import type { LeaderboardConfig, LeaderboardRow } from '../api/leaderboard.ts';
import { same, sameWalk, waitingText } from './leaderboardText.ts';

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

describe('the money that waits in cash (BT6)', () => {
  const row = (...firsts: (string | null)[]) =>
    ({
      symbols: firsts.map((first) => ({ first, strategy: first === null ? null : {} })),
    }) as unknown as LeaderboardRow;

  it('says from which day half of the symbols trade', () => {
    const text = waitingText(row('2015-01-05', '1999-01-04', null, '2009-02-02', '2012-01-02'));
    expect(text).toContain('the first on 04/01/1999, half of the 4 by 02/02/2009');
    expect(text).toContain('in the model’s account and in holding alike');
  });

  it('says nothing when they came in together, or when none did', () => {
    expect(waitingText(row('1999-01-04', '1999-01-11', '2009-02-02'))).toBeNull();
    expect(waitingText(row(null))).toBeNull();
    expect(waitingText(row())).toBeNull();
  });
});
