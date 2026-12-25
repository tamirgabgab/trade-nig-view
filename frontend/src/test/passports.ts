import type { Passport, PassportTest } from '../api/leaderboard.ts';

/** A robustness check (BT3) that passed its tests, but for those in `failed`. */
export const passport = (...failed: PassportTest['id'][]): Passport => ({
  made: '2026-12-25',
  keep_pct: 50,
  sharpe: 0.65,
  tests: (['costs', 'late', 'numbers', 'start', 'best_part', 'shuffled'] as const).map((id) => ({
    id,
    passed: !failed.includes(id),
    runs: 1,
    kept: failed.includes(id) ? 0.2 : 0.9,
    worst: 0.2,
    roles: 1,
    beaten: id === 'shuffled' ? 0.97 : null,
  })),
});
