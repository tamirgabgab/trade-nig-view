import type { LeaderboardConfig, Running } from '../api/leaderboard.ts';
import { format } from './formatNumber.ts';

/** A ratio with two decimals; none: a dash. */
export const ratio = (v: number | null | undefined) => format(v, 'ratio');

/** Whether an account does what the run's role asks (BT1); null: it was not judged. */
export const passText = (passes: boolean | null | undefined) =>
  passes === true ? 'Yes' : passes === false ? 'No' : '—';

/** Why a board's buttons are held: another run goes on. */
export const runningText = (running: Running) =>
  `${running === 'passport' ? 'A robustness check' : `The ${running.replace('_', '-')} leaderboard`} is running: one runs at a time.`;

/** The same choices (a run with them resumes). */
export const same = (a: LeaderboardConfig, b: LeaderboardConfig) =>
  JSON.stringify(a) === JSON.stringify(b);

/** The same walk: the configs without their tests on a family (QB3), which another Run redoes
 *  from the kept returns without walking again. */
export const sameWalk = (a: LeaderboardConfig, b: LeaderboardConfig) => {
  const walk = (c: LeaderboardConfig) => JSON.stringify({ ...c, family: null });
  return walk(a) === walk(b);
};

/** The next version: one more than the highest saved name's vN (gaps after a delete stay). */
export const nextVersion = (saved: readonly string[]) =>
  Math.max(0, ...saved.map((name) => Number(/ — v(\d+)/.exec(name)?.[1] ?? 0))) + 1;
