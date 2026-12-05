import type { LeaderboardConfig } from '../api/leaderboard.ts';
import { format } from './formatNumber.ts';

/** A ratio with two decimals; none: a dash. */
export const ratio = (v: number | null | undefined) => format(v, 'ratio');

/** The same choices (a run with them resumes). */
export const same = (a: LeaderboardConfig, b: LeaderboardConfig) =>
  JSON.stringify(a) === JSON.stringify(b);

/** The next version: one more than the highest saved name's vN (gaps after a delete stay). */
export const nextVersion = (saved: readonly string[]) =>
  Math.max(0, ...saved.map((name) => Number(/ — v(\d+)/.exec(name)?.[1] ?? 0))) + 1;
